"""POST /run_code: the Run Code button in coding mock interviews (Wandbox)."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api import auth
from app.api.client import client_ip
from app.api.ratelimit import RateLimiter
from app.tools.code_runner import MAX_CODE, MAX_STDIN, Language, run_code

router = APIRouter(tags=["interview"])
run_limiter = RateLimiter(limit=10, window_s=60)  # Wandbox is a free shared service; be a good neighbour


class RunRequest(BaseModel):
    language: Language
    code: str = Field(min_length=1, max_length=MAX_CODE)
    stdin: str = Field(default="", max_length=MAX_STDIN)


@router.post("/run_code")
def run(body: RunRequest, request: Request, account: dict | None = auth.Account) -> dict:
    """Compile and run the code; compile errors and wrong output come back as data, not HTTP errors."""
    run_limiter.check(account["user_id"] if account else client_ip(request))
    result = run_code(body.language, body.code, body.stdin)
    if "hint" in result:
        raise HTTPException(503, f"{result['error']} {result['hint']}")
    return result
