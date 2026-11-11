"""Chat endpoints: run the agent graph and stream what happens as Server-Sent Events."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.api.deps import get_graph
from app.api.sse import stream_run
from app.db import crud

router = APIRouter(tags=["chat"])
RECURSION_LIMIT = 60
Graph = Annotated[object, Depends(get_graph)]


class ChatRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, description="defaults to user_id (one ongoing conversation)")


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
def chat(req: ChatRequest, graph: Graph) -> StreamingResponse:
    """Send one message. The latest profile, resume and saved reports are attached so every agent sees them,
    even in a new chat or when the report was made on another page (another thread)."""
    resume = crud.latest_resume(req.user_id)
    graph_input = {"messages": [HumanMessage(req.message)], "user_id": req.user_id,
                   "user_profile": crud.get_profile(req.user_id) or {},
                   "resume_path": resume["file_path"] if resume else None,
                   **crud.latest_reports(req.user_id)}
    return _events(stream_run(graph, graph_input, _config(req.user_id, req.thread_id)))


@router.post("/resume_graph")
def resume_graph(req: ResumeRequest, graph: Graph) -> StreamingResponse:
    """Answer a pause (plan approval or interview question) and continue the run."""
    return _events(stream_run(graph, Command(resume=req.value), _config(req.user_id, req.thread_id)))
