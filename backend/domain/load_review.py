"""Reproducible window selection and persistence for the next load estimate."""
from datetime import date
from decimal import Decimal
from hashlib import sha256

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import croston, net_register, patrol_log


class Window(BaseModel):
    through_on: date
    days: int = Field(ge=10, le=45)
    horizon_days: int = Field(ge=1, le=14)
    alpha: Decimal = Field(default=Decimal("0.200"), ge=Decimal("0.05"), le=Decimal("0.95"),
                           max_digits=3, decimal_places=3)


def find(conn, forecast):
    row = conn.execute(
        "SELECT f.*, n.service_limit_kg FROM load_forecasts f "
        "JOIN interception_nets n ON f.net=n.code WHERE id=%s",
        (forecast,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Load forecast not found")
    return dict(row, service_due=row["expected_kg"] >= row["service_limit_kg"])


def evaluate(conn, net, params):
    installed = net_register.find(conn, net, lock=True)
    rows = patrol_log.complete_window(conn, net, params.through_on, params.days)
    sample = "\n".join(f"{row['patrol_on']},{row['caught_kg']}" for row in rows).encode()
    digest = sha256(sample).hexdigest()
    daily, event_count = croston.sba([float(row["caught_kg"]) for row in rows], float(params.alpha))
    total = round(daily * params.horizon_days, 3)
    existing = conn.execute(
        "SELECT id FROM load_forecasts WHERE net=%s AND through_on=%s AND days=%s AND horizon_days=%s "
        "AND alpha=%s AND sample_hash=%s",
        (net, params.through_on, params.days, params.horizon_days, params.alpha, digest),
    ).fetchone()
    if existing is None:
        existing = conn.execute(
            "INSERT INTO load_forecasts(net,through_on,days,horizon_days,days_with_catch,expected_kg,alpha,sample_hash) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (net, params.through_on, params.days, params.horizon_days, event_count, total, params.alpha, digest),
        ).fetchone()
    return {
        "id": existing["id"], "net": net, "days_with_catch": event_count,
        "sample_hash": digest, "expected_kg": total,
        "service_due": total >= float(installed["service_limit_kg"]),
    }
