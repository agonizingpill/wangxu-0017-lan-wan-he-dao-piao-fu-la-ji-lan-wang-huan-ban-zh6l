"""Site specifications for installed interception nets."""
from pydantic import BaseModel, Field

from core.errors import DomainError


class Installation(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9-]{3,26}$")
    reach_name: str = Field(min_length=3, max_length=100)
    span_cm: int = Field(ge=20, le=2000)
    service_limit_kg: float = Field(gt=0, le=5000, allow_inf_nan=False)


def add(conn, item):
    return conn.execute(
        "INSERT INTO interception_nets(code,reach_name,span_cm,service_limit_kg) "
        "VALUES (%s,%s,%s,%s) RETURNING *",
        (item.code, item.reach_name, item.span_cm, item.service_limit_kg),
    ).fetchone()


def find(conn, code, *, lock=False):
    sql = "SELECT * FROM interception_nets WHERE code=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Interception net not registered")
    return row
