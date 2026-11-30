"""Route queued forecast calculations through validated model inputs."""
from core.errors import DomainError
from domain import load_review


def run(conn, kind, payload):
    if kind == "forecast_catch":
        return load_review.evaluate(conn, payload["net"], load_review.Window.model_validate(payload["params"]))
    raise DomainError(422, "Unknown intermittent load task")
