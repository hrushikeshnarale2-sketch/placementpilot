"""Live job postings for the Resume page (Adzuna). Thin wrapper over app/tools/jobs_tool.py."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from app.api import auth
from app.api.client import client_ip
from app.api.ratelimit import RateLimiter
from app.tools.jobs_tool import live_jobs

router = APIRouter(tags=["jobs"])
jobs_limiter = RateLimiter(limit=10, window_s=60)  # protects the free Adzuna quota


@router.get("/jobs")
def jobs(request: Request, role: Annotated[str, Query(min_length=2, max_length=80)],
         company: Annotated[str | None, Query(max_length=80)] = None,
         location: Annotated[str | None, Query(max_length=60)] = None,
         account: dict | None = auth.Account) -> dict:
    """Open postings for a role, preferring `company`. 503 with a hint when the Adzuna keys are not set."""
    jobs_limiter.check(account["user_id"] if account else client_ip(request))
    result = live_jobs(role.strip(), (company or "").strip() or None, location)
    if "error" in result:
        raise HTTPException(503, f"{result['error']} {result['hint']}")
    return result
