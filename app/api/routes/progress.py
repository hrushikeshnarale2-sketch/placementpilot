"""Dashboard data, the saved plan, ticking tasks done, and the .ics download."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api import auth
from app.db import crud
from app.tools.planner_tools import write_ics
from app.tools.progress_tools import progress_summary

router = APIRouter(tags=["progress"])


@router.get("/progress/{user_id}")
def progress(user_id: str, account: dict | None = auth.Account) -> dict:
    auth.own(account, user_id, read=True)
    """ATS score history, latest weak topics, plan + completion, interview score trend."""
    return progress_summary(user_id)


@router.get("/plan/{user_id}.ics")
def plan_ics(user_id: str, account: dict | None = auth.Account) -> FileResponse:
    auth.own(account, user_id, read=True)
    """Download the latest approved plan as a calendar file."""
    plan = latest_plan(user_id, account)
    path = write_ics(plan["plan"], user_id)
    return FileResponse(path, media_type="text/calendar", filename="placementpilot-plan.ics")


# Declared after the .ics route: "/plan/{user_id}" would otherwise also match "demo.ics".
@router.get("/plan/{user_id}")
def latest_plan(user_id: str, account: dict | None = auth.Account) -> dict:
    auth.own(account, user_id, read=True)
    plan = crud.latest_plan(user_id, approved_only=True)
    if plan is None:
        raise HTTPException(404, "No approved plan yet. Ask the chat for a study plan and approve it.")
    return plan


class TaskDone(BaseModel):
    done: bool = True


@router.patch("/plan/{user_id}/tasks/{index}")
def mark_task(user_id: str, index: int, body: TaskDone, account: dict | None = auth.Account) -> dict:
    """Tick (or untick) one task of the latest approved plan."""
    auth.own(account, user_id)
    plan = latest_plan(user_id, account)
    tasks = plan["plan"]
    if not 0 <= index < len(tasks):
        raise HTTPException(404, f"Task {index} does not exist (plan has {len(tasks)} tasks).")
    tasks[index] = {**tasks[index], "done": body.done}
    crud.update_plan_tasks(plan["id"], tasks)
    done = sum(bool(t.get("done")) for t in tasks)
    return {"index": index, "done": body.done, "completion": round(done / len(tasks), 3)}
