"""Per-user rate limit for the endpoints that call the LLM.

A sliding window in memory: enough for one machine and no extra dependency. It protects the free Groq quota
from one user (or a stuck script) and keeps the app responsive for everyone else.
"""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException

from app.core.logging import get_logger

log = get_logger(__name__)


class RateLimiter:
    def __init__(self, limit: int = 20, window_s: float = 60.0):
        self.limit, self.window_s = limit, window_s
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()  # FastAPI runs sync endpoints in a thread pool

    def check(self, key: str, now: float | None = None) -> None:
        """Count one request for `key`; raise HTTP 429 when the window is full."""
        now = time.monotonic() if now is None else now
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] >= self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                wait = int(self.window_s - (now - q[0])) + 1
                when = f"{wait} s" if wait < 120 else f"{wait // 60} min" if wait < 7200 else f"{wait // 3600} h"
                raise HTTPException(429, f"Too many messages. Wait {when} and try again.",
                                    headers={"Retry-After": str(wait)})
            q.append(now)


chat_limiter = RateLimiter(limit=20, window_s=60)
# A daily cap as well: 20 a minute all day would still let one account use up the shared free Groq quota.
chat_daily_limiter = RateLimiter(limit=200, window_s=24 * 3600)
