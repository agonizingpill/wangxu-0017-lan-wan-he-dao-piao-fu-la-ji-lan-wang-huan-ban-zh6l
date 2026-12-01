"""Reproducible window selection and persistence for the next load estimate.

A forecast is a credential: it stores the exact observed sample it was computed
from, so a later patrol correction never rewrites what was estimated at the
time. Whether a stored credential is still current is decided by comparing its
``sample_hash`` with the hash of the window as it stands today.
"""
from datetime import date
from decimal import Decimal
from hashlib import sha256

from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import croston, net_register, patrol_log

# Forecast status values returned to clients.
UPDATED = "updated"                      # a credential matches today's sample
PENDING_RECOMPUTE = "pending_recompute"  # the sample changed; a re-run is needed
UNESTIMABLE = "unestimable"              # the window cannot yield a load estimate


class Window(BaseModel):
    through_on: date
    days: int = Field(ge=10, le=45)
    horizon_days: int = Field(ge=1, le=14)
    alpha: Decimal = Field(default=Decimal("0.200"), ge=Decimal("0.05"), le=Decimal("0.95"),
                           max_digits=3, decimal_places=3)


def _hash(rows):
    sample = "\n".join(
        f"{row['patrol_on']},{row['outcome']},{row['caught_kg']}" for row in rows
    ).encode()
    return sha256(sample).hexdigest()


def _arrival_rows(rows):
    """Checked-day rows in date order; a closed reach is not an arrival."""
    return [row for row in rows if row["outcome"] == "checked"]


def inspect_window(conn, net, params, *, lock=False):
    """Describe the current sample for a window without writing anything.

    ``missing`` lists days with no inspection at all. A closed day is present in
    ``rows`` but never counts as an arrival, so a window of only closed days has
    no ``arrivals``.
    """
    rows, missing = patrol_log.window(conn, net, params.through_on, params.days, lock=lock)
    return {
        "rows": rows,
        "arrivals": _arrival_rows(rows),
        "missing": missing,
        "sample_hash": _hash(rows),
    }


def _sample_payload(rows):
    return [
        {"patrol_on": row["patrol_on"].isoformat(),
         "outcome": row["outcome"],
         "caught_kg": None if row["caught_kg"] is None else float(row["caught_kg"])}
        for row in rows
    ]


def _status(sample, stored_hash):
    if sample["missing"] or not sample["arrivals"]:
        return UNESTIMABLE
    if sample["sample_hash"] == stored_hash:
        return UPDATED
    return PENDING_RECOMPUTE


def _current_row(conn, net, params, digest):
    return conn.execute(
        "SELECT id FROM load_forecasts WHERE net=%s AND through_on=%s AND days=%s AND horizon_days=%s "
        "AND alpha=%s AND sample_hash=%s",
        (net, params.through_on, params.days, params.horizon_days, params.alpha, digest),
    ).fetchone()


def _fail(sample, params):
    """Raise the 409 that explains why the window cannot be estimated."""
    if sample["missing"]:
        dates = ", ".join(day.isoformat() for day in sample["missing"])
        raise DomainError(409, f"Patrol window is missing {dates}")
    dates = ", ".join(row["patrol_on"].isoformat() for row in sample["rows"])
    raise DomainError(409, f"Reach was closed the entire window; cannot estimate: {dates}")


def evaluate(conn, net, params):
    """Compute and persist a forecast credential for the window.

    Missing inspections and an entirely closed window raise a 409. The stored
    row embeds the exact sample, so re-evaluating an unchanged window reuses the
    same credential while a corrected sample yields a new one.
    """
    installed = net_register.find(conn, net, lock=True)
    sample = inspect_window(conn, net, params, lock=True)
    if sample["missing"] or not sample["arrivals"]:
        _fail(sample, params)
    result = croston.sba([float(row["caught_kg"]) for row in sample["arrivals"]], params.alpha)
    total = round(result["daily_kg"] * params.horizon_days, 3)
    existing = _current_row(conn, net, params, sample["sample_hash"])
    if existing is None:
        conn.execute(
            "INSERT INTO load_forecasts(net,through_on,days,horizon_days,days_with_catch,expected_kg,"
            "alpha,sample_hash,sample,daily_kg) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (net,through_on,days,horizon_days,alpha,sample_hash) DO NOTHING",
            (net, params.through_on, params.days, params.horizon_days, result["days_with_catch"], total,
             params.alpha, sample["sample_hash"], Jsonb(_sample_payload(sample["rows"])),
             result["daily_kg"]),
        )
        existing = _current_row(conn, net, params, sample["sample_hash"])
    return {
        "id": existing["id"], "net": net, "days_with_catch": result["days_with_catch"],
        "sample_hash": sample["sample_hash"], "expected_kg": total,
        "service_due": total >= float(installed["service_limit_kg"]),
        "status": UPDATED,
        "sample": _sample_payload(sample["rows"]),
    }


def find(conn, forecast):
    """Return a stored credential with its own sample and estimate.

    ``status`` compares that credential with the window as it stands now, so a
    corrected patrol shows ``pending_recompute``/``unestimable`` while
    ``expected_kg`` and ``stored_sample`` keep describing what was computed at
    the time.
    """
    row = conn.execute(
        "SELECT f.*, n.service_limit_kg FROM load_forecasts f "
        "JOIN interception_nets n ON f.net=n.code WHERE id=%s",
        (forecast,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Load forecast not found")
    params = Window(through_on=row["through_on"], days=row["days"],
                    horizon_days=row["horizon_days"], alpha=row["alpha"])
    sample = inspect_window(conn, row["net"], params)
    return dict(
        row,
        service_due=row["expected_kg"] >= row["service_limit_kg"],
        status=_status(sample, row["sample_hash"]),
        stored_sample=row["sample"],
        missing_dates=[day.isoformat() for day in sample["missing"]],
    )


def compare(conn, net, params):
    """Report a window's status without writing a credential.

    ``updated`` when a credential matching today's sample exists, ``unestimable``
    when the window has missing inspections or is entirely closed, and
    ``pending_recompute`` when the window can be estimated but no credential
    matches today's sample yet (including after a correction).
    """
    net_register.find(conn, net)
    sample = inspect_window(conn, net, params)
    match = conn.execute(
        "SELECT id FROM load_forecasts WHERE net=%s AND through_on=%s AND days=%s "
        "AND horizon_days=%s AND alpha=%s AND sample_hash=%s ORDER BY id DESC LIMIT 1",
        (net, params.through_on, params.days, params.horizon_days, params.alpha, sample["sample_hash"]),
    ).fetchone()
    latest = conn.execute(
        "SELECT id FROM load_forecasts WHERE net=%s AND through_on=%s AND days=%s "
        "AND horizon_days=%s AND alpha=%s ORDER BY id DESC LIMIT 1",
        (net, params.through_on, params.days, params.horizon_days, params.alpha),
    ).fetchone()
    if sample["missing"] or not sample["arrivals"]:
        status = UNESTIMABLE
    elif match is not None:
        status = UPDATED
    else:
        status = PENDING_RECOMPUTE
    return {
        "net": net, "through_on": params.through_on, "days": params.days,
        "horizon_days": params.horizon_days, "alpha": params.alpha,
        "status": status,
        "forecast": match["id"] if match else (latest["id"] if latest else None),
        "missing_dates": [day.isoformat() for day in sample["missing"]],
        "sample_hash": sample["sample_hash"],
    }
