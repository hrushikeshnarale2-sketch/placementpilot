"""Helpers shared by all tools: the error contract and HTTP with timeout + retry."""

import time
from typing import Any

import httpx

from app.core.logging import get_logger

log = get_logger(__name__)

TIMEOUT_S = 15.0
RETRIES = 2


def tool_error(error: str, hint: str) -> dict:
    """The one error shape every tool returns, so agents can explain problems instead of crashing."""
    return {"error": error, "hint": hint}


def is_error(result: Any) -> bool:
    return isinstance(result, dict) and "error" in result


class HTTPError(Exception):
    """Non-retryable HTTP failure carrying the status code."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def request_json(method: str, url: str, *, retries: int = RETRIES, backoff: float = 0.5, **kwargs: Any) -> Any:
    """HTTP request returning parsed JSON.

    Retries network errors and 5xx/429 responses `retries` times with exponential backoff;
    4xx errors are raised immediately as HTTPError (retrying a 404 never helps).
    """
    kwargs.setdefault("timeout", TIMEOUT_S)
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = httpx.request(method, url, **kwargs)
            if resp.status_code < 400:
                return resp.json()
            if resp.status_code != 429 and resp.status_code < 500:
                raise HTTPError(resp.status_code, f"{resp.status_code} from {url}")
            last_exc = HTTPError(resp.status_code, f"{resp.status_code} from {url}")
        except httpx.HTTPError as exc:  # timeouts, connection errors
            last_exc = exc
        if attempt < retries:
            time.sleep(backoff * (2 ** attempt))
    log.warning("Request failed after %d attempts: %s", retries + 1, last_exc)
    assert last_exc is not None
    raise last_exc
