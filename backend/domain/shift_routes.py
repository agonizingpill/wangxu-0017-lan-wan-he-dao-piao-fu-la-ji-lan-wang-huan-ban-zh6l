"""Dispatch, cancel and settle net changeovers."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import handover, shifts

router = APIRouter(prefix="/changeovers", tags=["Changeover shifts"])


@router.post("", status_code=201)
def book(body: shifts.Booking, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return shifts.book(conn, body, actor["username"])


@router.post("/{shift}/depart")
def depart(shift: int, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return handover.leave(conn, shift)


@router.post("/{shift}/cancel")
def cancel(shift: int, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return handover.cancel(conn, shift)


@router.post("/{shift}/receipt", status_code=201)
def sign(shift: int, body: handover.Receipt, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return handover.sign(conn, shift, body)


@router.get("/{shift}")
def detail(shift: int, _actor=Depends(allow())):
    with transaction() as conn:
        return handover.detail(conn, shift)
