"""Register inspected spare curtains and track finite daily crew slots."""
from datetime import date

from pydantic import BaseModel, Field

from core.errors import DomainError


class Spare(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    span_cm: int = Field(ge=20, le=2000)
    inspected_at: date


class Team(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    on_duty: date
    max_shifts: int = Field(ge=1, le=4)


def add_spare(conn, spare):
    return conn.execute(
        "INSERT INTO spare_curtains(code,span_cm,inspected_at) VALUES (%s,%s,%s) RETURNING *",
        (spare.code, spare.span_cm, spare.inspected_at),
    ).fetchone()


def add_team(conn, team):
    return conn.execute(
        "INSERT INTO shift_teams(code,on_duty,max_shifts) VALUES (%s,%s,%s) RETURNING *",
        (team.code, team.on_duty, team.max_shifts),
    ).fetchone()


def lock_resources(conn, spare_code, team_code):
    spare = conn.execute("SELECT * FROM spare_curtains WHERE code=%s FOR UPDATE", (spare_code,)).fetchone()
    team = conn.execute("SELECT * FROM shift_teams WHERE code=%s FOR UPDATE", (team_code,)).fetchone()
    if spare is None or team is None:
        raise DomainError(404, "Spare curtain or duty team not found")
    return spare, team


def move_spare(conn, code, stage):
    conn.execute("UPDATE spare_curtains SET stage=%s WHERE code=%s", (stage, code))


def used_slots(conn, team_code):
    return conn.execute(
        "SELECT count(*) AS slots FROM changeovers WHERE team=%s AND stage<>'cancelled'",
        (team_code,),
    ).fetchone()["slots"]
