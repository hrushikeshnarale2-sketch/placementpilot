"""Shared graph state (Part A8). Every node reads and writes this one TypedDict."""

from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages

AgentName = Literal["resume", "coding", "interview", "planner", "company_qa", "FINISH"]
AGENTS: tuple[str, ...] = ("resume", "coding", "interview", "planner", "company_qa")
MAX_HOPS = 6


class PilotState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    user_id: str
    user_profile: dict
    resume_path: str | None          # latest uploaded resume file
    resume_data: dict | None
    ats_report: dict | None
    github_report: dict | None
    coding_report: dict | None
    study_plan: list | None
    pending_plan: dict | None        # plan waiting for the student's approval
    interview_session: dict | None
    next_agent: AgentName
    route_reason: str
    hops: int
    action: dict | None              # a page button's fixed request ({kind: plan|ats, ...}); None in chat
