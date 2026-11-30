"""Inspect spares and publish duty-team allocations."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import availability

router = APIRouter(tags=["Duty resources"])


@router.get("/spares")
def spares(_actor=Depends(allow())):
    with transaction() as conn:
        return conn.execute("SELECT * FROM spare_curtains ORDER BY code").fetchall()


@router.post("/spares", status_code=201)
def add_spare(body: availability.Spare, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return availability.add_spare(conn, body)


@router.get("/duty-teams")
def teams(_actor=Depends(allow())):
    with transaction() as conn:
        return conn.execute(
            "SELECT t.*, count(c.id) AS used_slots FROM shift_teams t "
            "LEFT JOIN changeovers c ON t.code=c.team AND c.stage<>'cancelled' GROUP BY t.code ORDER BY t.code"
        ).fetchall()


@router.post("/duty-teams", status_code=201)
def add_team(body: availability.Team, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return availability.add_team(conn, body)
