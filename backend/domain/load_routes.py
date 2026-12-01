"""Forecast submission and review from the independent worker."""
from datetime import date

from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain import load_review, net_register

router = APIRouter(tags=["Catch forecasts"])


@router.post("/nets/{net}/load-forecasts", status_code=202)
def predict(net: str, params: load_review.Window, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        net_register.find(conn, net, lock=True)
        return enqueue(conn, "forecast_catch", {"net": net, "params": params.model_dump(mode="json")})


@router.get("/load-forecasts/{forecast}")
def forecast(forecast: int, _actor=Depends(allow())):
    with transaction() as conn:
        return load_review.find(conn, forecast)


@router.get("/nets/{net}/load-forecasts/status")
def status(
    net: str,
    through_on: date,
    days: int = Query(ge=10, le=45),
    horizon_days: int = Query(ge=1, le=14),
    alpha: float = Query(default=0.2, ge=0.05, le=0.95),
    _actor=Depends(allow()),
):
    """Report whether a window is updated, pending recompute, or unestimable."""
    params = load_review.Window(
        through_on=through_on, days=days, horizon_days=horizon_days, alpha=alpha
    )
    with transaction() as conn:
        return load_review.compare(conn, net, params)
