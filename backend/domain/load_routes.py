"""Forecast submission and review from the independent worker."""
from fastapi import APIRouter, Depends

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
