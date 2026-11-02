"""Disk cache for slow / rate-limited API calls (GitHub, LeetCode, Codeforces).

Usage:
    @cached(ttl=6 * 3600)
    def fetch_user(username: str) -> dict: ...
"""

import functools
import hashlib
import json
from collections.abc import Callable
from typing import Any, TypeVar

import diskcache

from app.core.config import get_settings

F = TypeVar("F", bound=Callable[..., Any])
SIX_HOURS = 6 * 3600

_cache: diskcache.Cache | None = None


def get_cache() -> diskcache.Cache:
    """Return the process-wide cache, creating the directory on first use."""
    global _cache
    if _cache is None:
        settings = get_settings()
        _cache = diskcache.Cache(str(settings.path(settings.cache_dir)))
    return _cache


def _make_key(func: Callable[..., Any], args: tuple, kwargs: dict) -> str:
    """Stable key from function name + arguments (JSON so it is readable and deterministic)."""
    payload = json.dumps([func.__module__, func.__qualname__, args, kwargs], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def cached(ttl: int = SIX_HOURS) -> Callable[[F], F]:
    """Cache a function's return value on disk for `ttl` seconds.

    Results that are error dicts (`{"error": ...}`) are not cached, so a
    temporary API failure doesn't stick around for six hours.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            cache = get_cache()
            key = _make_key(func, args, kwargs)
            hit = cache.get(key, default=None)
            if hit is not None:
                return hit
            result = func(*args, **kwargs)
            if not (isinstance(result, dict) and "error" in result):
                cache.set(key, result, expire=ttl)
            return result

        return wrapper  # type: ignore[return-value]

    return decorator
