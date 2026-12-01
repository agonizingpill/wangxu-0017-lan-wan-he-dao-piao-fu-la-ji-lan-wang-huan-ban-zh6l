"""Reserve a spare curtain and crew place from a qualifying load forecast."""
from datetime import date, timedelta

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import availability, load_review, net_register


class Booking(BaseModel):
    forecast: int = Field(gt=0)
    spare: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    team: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    scheduled_on: date


def book(conn, booking, dispatcher):
    estimate = load_review.find(conn, booking.forecast)
    net = net_register.find(conn, estimate["net"], lock=True)
    if estimate["status"] != load_review.UPDATED:
        raise DomainError(409, f"Forecast is {estimate['status']}; recompute it before booking")
    if not estimate["service_due"]:
        raise DomainError(409, "Estimated capture does not justify replacing this net")
    start = estimate["through_on"]
    if not start < booking.scheduled_on <= start + timedelta(days=estimate["horizon_days"]):
        raise DomainError(409, "Shift lies outside the forecast service horizon")
    spare, team = availability.lock_resources(conn, booking.spare, booking.team)
    if spare["stage"] != "ready":
        raise DomainError(409, "Replacement curtain is already committed")
    if spare["span_cm"] != net["span_cm"]:
        raise DomainError(409, "Replacement curtain span does not match the interception site")
    if not booking.scheduled_on - timedelta(days=30) <= spare["inspected_at"] <= booking.scheduled_on:
        raise DomainError(409, "Replacement curtain has no valid inspection on shift day")
    if team["on_duty"] != booking.scheduled_on or availability.used_slots(conn, booking.team) >= team["max_shifts"]:
        raise DomainError(409, "Duty team has no available slot on shift day")
    booked = conn.execute(
        "INSERT INTO changeovers(forecast,net,spare,team,scheduled_on,assigned_by) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (booking.forecast, net["code"], booking.spare, booking.team, booking.scheduled_on, dispatcher),
    ).fetchone()
    availability.move_spare(conn, booking.spare, "reserved")
    return booked


def find(conn, shift, *, lock=False):
    sql = "SELECT * FROM changeovers WHERE id=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (shift,)).fetchone()
    if row is None:
        raise DomainError(404, "Changeover shift not found")
    return row


def transition(conn, shift, stage):
    return conn.execute(
        "UPDATE changeovers SET stage=%s WHERE id=%s RETURNING *",
        (stage, shift),
    ).fetchone()
