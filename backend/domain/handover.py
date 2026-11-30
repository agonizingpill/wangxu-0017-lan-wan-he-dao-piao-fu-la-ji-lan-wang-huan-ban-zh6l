"""Control departure and issue dual-witness custody receipts for removed catch."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import availability, shifts


class Receipt(BaseModel):
    removed_bag: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    actual_caught_kg: float = Field(ge=0, le=5000, allow_inf_nan=False)
    operator_name: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    checked_by: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")


def leave(conn, shift):
    row = shifts.find(conn, shift, lock=True)
    if row["stage"] != "booked":
        raise DomainError(409, "Only booked shifts can depart")
    return shifts.transition(conn, shift, "in_field")


def cancel(conn, shift):
    row = shifts.find(conn, shift, lock=True)
    if row["stage"] != "booked":
        raise DomainError(409, "A dispatched shift cannot be cancelled")
    availability.move_spare(conn, row["spare"], "ready")
    return shifts.transition(conn, shift, "cancelled")


def sign(conn, shift, body):
    row = shifts.find(conn, shift, lock=True)
    if row["stage"] != "in_field":
        raise DomainError(409, "Receipt requires an in-field shift")
    if body.operator_name == body.checked_by:
        raise DomainError(409, "Receipt requires two distinct field witnesses")
    receipt = conn.execute(
        "INSERT INTO changeover_receipts(changeover,removed_bag,actual_caught_kg,operator_name,checked_by) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (shift, body.removed_bag, body.actual_caught_kg, body.operator_name, body.checked_by),
    ).fetchone()
    availability.move_spare(conn, row["spare"], "mounted")
    return {"shift": shifts.transition(conn, shift, "completed"), "receipt": receipt}


def detail(conn, shift):
    return {
        "shift": shifts.find(conn, shift),
        "receipt": conn.execute("SELECT * FROM changeover_receipts WHERE changeover=%s", (shift,)).fetchone(),
    }
