"""Record inspected zero-catch days separately from closed reaches."""
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from core.errors import DomainError
from domain import net_register


class Patrol(BaseModel):
    patrol_on: date
    outcome: Literal["checked", "closed"]
    caught_kg: float | None = Field(default=None, ge=0, le=5000, allow_inf_nan=False)
    field_note: str = Field(min_length=3, max_length=280)

    @model_validator(mode="after")
    def observed_catch(self):
        if (self.outcome == "checked") != (self.caught_kg is not None):
            raise ValueError("A checked patrol requires a recorded weight; a closed reach has no observation")
        return self


def record(conn, net, patrol):
    net_register.find(conn, net, lock=True)
    return conn.execute(
        "INSERT INTO patrols(net,patrol_on,outcome,caught_kg,field_note) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (net, patrol.patrol_on, patrol.outcome, patrol.caught_kg, patrol.field_note),
    ).fetchone()


def read_interval(conn, net, start, end):
    return conn.execute(
        "SELECT * FROM patrols WHERE net=%s AND patrol_on BETWEEN %s AND %s ORDER BY patrol_on",
        (net, start, end),
    ).fetchall()


def complete_window(conn, net, through_on, days):
    start = through_on - timedelta(days=days - 1)
    rows = read_interval(conn, net, start, through_on)
    by_date = {row["patrol_on"]: row for row in rows}
    for offset in range(days):
        day = start + timedelta(days=offset)
        if day not in by_date:
            raise DomainError(409, f"Patrol window is missing {day}")
        if by_date[day]["outcome"] != "checked":
            raise DomainError(409, f"Patrol window contains closed reach on {day}")
    return rows
