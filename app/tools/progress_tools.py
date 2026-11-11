"""save_progress / get_progress tools (Part A9 #12), backed by the SQLAlchemy layer."""

from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.db import crud
from app.tools.common import tool_error

Kind = Literal["ats", "github", "coding", "plan"]


def progress_summary(user_id: str, db_url: str | None = None) -> dict:
    """Everything the dashboard needs: report history, latest plan with completion, interview trend."""
    reports = crud.list_reports(user_id, db_url=db_url)
    plan = crud.latest_plan(user_id, db_url=db_url)
    interviews = crud.list_interviews(user_id, db_url=db_url)
    tasks = (plan or {}).get("plan") or []
    coding = [r for r in reports if r["kind"] == "coding"]
    latest = {kind: next((r["data"] for r in reversed(reports) if r["kind"] == kind), None)
              for kind in ("ats", "github", "coding")}
    return {
        "user_id": user_id,
        "ats_history": [{"date": r["created_at"], "score": r["data"].get("score")} for r in reports if r["kind"] == "ats"],
        "weak_topics": coding[-1]["data"].get("weak_topics", []) if coding else [],
        "latest_ats": latest["ats"],  # full report so the Resume page can draw the breakdown
        "latest_github": latest["github"],
        "latest_coding": latest["coding"],
        "plan": plan,
        "plan_completion": round(sum(bool(t.get("done")) for t in tasks) / len(tasks), 3) if tasks else None,
        "interview_trend": [{"date": i["started_at"], "company": i["company"],
                             "avg": (i["summary"] or {}).get("average")} for i in interviews],
        "interviews": interviews,
        "guard_events": crud.guard_counts(user_id, db_url=db_url),  # how often each guardrail fired
    }


class SaveArgs(BaseModel):
    user_id: str
    kind: Kind = Field(description="ats | github | coding | plan")
    payload: dict | list = Field(description="the report dict, or the list of plan tasks for kind='plan'")


@tool("save_progress", args_schema=SaveArgs)
def save_progress(user_id: str, kind: str, payload: dict | list) -> dict:
    """Store a report (ATS, GitHub, coding) or a study plan in the student's history."""
    try:
        if kind == "plan":
            if not isinstance(payload, list):
                return tool_error("A plan must be a list of tasks.", "Pass the `plan` list from generate_study_plan.")
            return {"saved": True, "plan_id": crud.save_plan(user_id, payload)}
        if not isinstance(payload, dict) or "error" in payload:
            return tool_error("Nothing valid to save.", "Only save successful reports.")
        return {"saved": True, "report_id": crud.add_report(user_id, kind, payload)}
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Saving failed: {exc}", "Check DATABASE_URL in .env.")


class GetArgs(BaseModel):
    user_id: str


@tool("get_progress", args_schema=GetArgs)
def get_progress(user_id: str) -> dict:
    """Get the student's history: ATS scores over time, latest weak topics, plan completion, interview scores."""
    try:
        return progress_summary(user_id)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Could not read progress: {exc}", "Check DATABASE_URL in .env.")
