"""Save agent results to the database without ever failing the conversation turn."""

from app.core.logging import get_logger
from app.db import crud

log = get_logger(__name__)


def save_report(state: dict, kind: str, data: dict) -> None:
    try:
        crud.add_report(state.get("user_id", "demo"), kind, data)
    except Exception as exc:  # noqa: BLE001 - a DB hiccup must not lose the user's answer
        log.warning("Could not save %s report: %s", kind, exc)
