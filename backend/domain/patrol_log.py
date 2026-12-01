"""Record inspected zero-catch days separately from closed reaches."""
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from core.errors import DomainError
from domain import net_register


class Observation(BaseModel):
    outcome: Literal["checked", "closed"]
    caught_kg: float | None = Field(default=None, ge=0, le=5000, allow_inf_nan=False)
    field_note: str = Field(min_length=3, max_length=280)

    @model_validator(mode="after")
    def observed_catch(self):
        if (self.outcome == "checked") != (self.caught_kg is not None):
            raise ValueError("A checked patrol requires a recorded weight; a closed reach has no observation")
        return self


class Patrol(Observation):
    patrol_on: date


def record(conn, net, patrol):
    net_register.find(conn, net, lock=True)
    return conn.execute(
        "INSERT INTO patrols(net,patrol_on,outcome,caught_kg,field_note) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (net, patrol.patrol_on, patrol.outcome, patrol.caught_kg, patrol.field_note),
    ).fetchone()


def correct(conn, net, patrol_on, observation):
    """Amend an existing patrol and report the forecast windows it affects."""
    net_register.find(conn, net, lock=True)
    row = conn.execute(
        "UPDATE patrols SET outcome=%s, caught_kg=%s, field_note=%s "
        "WHERE net=%s AND patrol_on=%s RETURNING *",
        (observation.outcome, observation.caught_kg, observation.field_note, net, patrol_on),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Patrol record not found")
    affected = conn.execute(
        "SELECT DISTINCT through_on, days, horizon_days, alpha FROM load_forecasts "
        "WHERE net=%s AND patrol_on BETWEEN through_on - (days - 1) AND through_on "
        "ORDER BY through_on, days, horizon_days, alpha",
        (net, patrol_on),
    ).fetchall()
    return {"patrol": row, "affected": [dict(item) for item in affected]}


def read_interval(conn, net, start, end, *, lock=False):
    return conn.execute(
        "SELECT * FROM patrols WHERE net=%s AND patrol_on BETWEEN %s AND %s ORDER BY patrol_on"
        + (" FOR SHARE" if lock else ""),
        (net, start, end),
    ).fetchall()


def window(conn, net, through_on, days, *, lock=False):
    """Return every present patrol in the window plus the dates never inspected.

    A day with a ``closed`` record is present but not an arrival; only a day with
    no record at all is a missing inspection. ``lock`` shares-locks the rows so a
    concurrent correction cannot amend them between reading and estimating.
    """
    start = through_on - timedelta(days=days - 1)
    by_date = {row["patrol_on"]: row for row in read_interval(conn, net, start, through_on, lock=lock)}
    rows, missing = [], []
    for offset in range(days):
        day = start + timedelta(days=offset)
        found = by_date.get(day)
        if found is None:
            missing.append(day)
        else:
            rows.append(found)
    return rows, missing
