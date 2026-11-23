"""Chat endpoints: run the agent graph and stream what happens as Server-Sent Events."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.api import auth
from app.api.deps import get_graph
from app.api.ratelimit import chat_daily_limiter, chat_limiter
from app.api.sse import fixed_reply, stream_run
from app.core.guard import chat_guard, mask_pii
from app.core.logging import get_logger
from app.db import crud

router = APIRouter(tags=["chat"])
log = get_logger(__name__)
RECURSION_LIMIT = 60
Graph = Annotated[object, Depends(get_graph)]


class PageAction(BaseModel):
    """A page button's fixed request: it goes straight to one agent instead of through the router."""
    kind: Literal["plan", "ats", "interview"]
    company: str | None = Field(default=None, max_length=100)
    role: str | None = Field(default=None, max_length=100)
    jd_text: str | None = Field(default=None, max_length=20000)


class ChatRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, description="defaults to user_id (one ongoing conversation)")
    action: PageAction | None = None


class ResumeRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    thread_id: str | None = None
    value: dict | str = Field(description='plan: {"action": "approve|edit|reject", "instructions"?}; interview: answer text')


def _config(user_id: str, thread_id: str | None) -> dict:
    return {"configurable": {"thread_id": thread_id or user_id}, "recursion_limit": RECURSION_LIMIT}


def _events(stream) -> StreamingResponse:
    # no-cache + no buffering so the browser receives each event immediately.
    return StreamingResponse(stream, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/chat")
def chat(req: ChatRequest, graph: Graph, account: dict | None = auth.Account) -> StreamingResponse:
    """Send one message. The latest profile, resume and saved reports are attached so every agent sees them,
    even in a new chat or when the report was made on another page (another thread)."""
    own_thread(account, req.user_id, req.thread_id)
    limit(req.user_id)
    thread = req.thread_id or req.user_id
    if guarded := chat_guard(req.message):
        kind, reply = guarded
        log_guard(req.user_id, kind, req.message)
        return _events(fixed_reply(thread, reply, kind))
    resume = crud.latest_resume(req.user_id)
    # Emails and phone numbers in a pasted JD or message are masked before they reach the LLM or traces.
    graph_input = {"messages": [HumanMessage(mask_pii(req.message))], "user_id": req.user_id,
                   "user_profile": crud.get_profile(req.user_id) or {},
                   "resume_path": resume["file_path"] if resume else None,
                   "action": req.action.model_dump() if req.action else None,
                   **crud.latest_reports(req.user_id)}
    return _events(stream_run(graph, graph_input, _config(req.user_id, req.thread_id)))


@router.post("/resume_graph")
def resume_graph(req: ResumeRequest, graph: Graph, account: dict | None = auth.Account) -> StreamingResponse:
    """Answer a pause (plan approval or interview question) and continue the run."""
    own_thread(account, req.user_id, req.thread_id)
    limit(req.user_id)
    value = req.value
    if isinstance(value, str):
        value = mask_pii(value)
    elif isinstance(value.get("instructions"), str):
        value = {**value, "instructions": mask_pii(value["instructions"])}
    return _events(stream_run(graph, Command(resume=value), _config(req.user_id, req.thread_id)))


def own_thread(account: dict | None, user_id: str, thread_id: str | None) -> None:
    """The request must be for the caller's own data, and conversation threads are namespaced by user id
    (`<user_id>` or `<user_id>-...`), so nobody can read or continue someone else's conversation."""
    auth.own(account, user_id)
    if account is not None and thread_id and thread_id != user_id and not thread_id.startswith(user_id + "-"):
        raise HTTPException(403, "That conversation belongs to another account.")


def limit(user_id: str) -> None:
    """Apply the per-user rate limit, recording when it blocks."""
    try:
        chat_limiter.check(user_id)
        chat_daily_limiter.check(user_id)
    except HTTPException:
        log_guard(user_id, "rate_limit", "")
        raise


def log_guard(user_id: str, kind: str, text: str) -> None:
    """Record a guardrail trigger; a logging failure never blocks the reply."""
    try:
        crud.add_guard_event(user_id, kind, text)
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not record guard event: %s", exc)
