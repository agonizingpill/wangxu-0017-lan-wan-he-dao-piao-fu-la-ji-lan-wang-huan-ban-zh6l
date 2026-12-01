"""Patrol log and net registry API."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain import net_register, patrol_log

router = APIRouter(prefix="/nets", tags=["Interception patrols"])


@router.get("")
def nets(_actor=Depends(allow())):
    with transaction() as conn:
        return conn.execute("SELECT * FROM interception_nets ORDER BY code").fetchall()


@router.post("", status_code=201)
def register(body: net_register.Installation, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return net_register.add(conn, body)


@router.post("/{net}/patrols", status_code=201)
def record(net: str, body: patrol_log.Patrol, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return patrol_log.record(conn, net, body)


@router.put("/{net}/patrols/{patrol_on}")
def correct(net: str, patrol_on: date, body: patrol_log.Observation,
            _actor=Depends(allow("operator", "admin"))):
    """Amend a patrol, then invalidate and recompute the windows it touches.

    Every earlier credential keeps its own stored sample and value; a re-run
    writes a new credential built from the corrected observations.
    """
    with transaction() as conn:
        result = patrol_log.correct(conn, net, patrol_on, body)
        result["recompute"] = [
            enqueue(conn, "forecast_catch", {
                "net": net,
                "params": {"through_on": window["through_on"].isoformat(), "days": window["days"],
                           "horizon_days": window["horizon_days"], "alpha": str(window["alpha"])},
            })["id"]
            for window in result["affected"]
        ]
        return result


@router.get("/{net}/patrols")
def window(net: str, through_on: date, days: int = Query(ge=1, le=90), _actor=Depends(allow())):
    with transaction() as conn:
        net_register.find(conn, net)
        return patrol_log.read_interval(conn, net, through_on - timedelta(days=days-1), through_on)
