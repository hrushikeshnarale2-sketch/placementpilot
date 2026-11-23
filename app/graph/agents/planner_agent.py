"""Planner: generate a plan, pause for the student's approval (LangGraph interrupt), then export.

Two nodes instead of one ReAct agent, because `interrupt()` re-runs its node from the top
when the graph resumes. Generating in `planner` and pausing in `planner_review` means
resuming never regenerates (or re-pays for) the plan.

Resume values for the interrupt:
    {"action": "approve"} -> save as approved + write .ics
    {"action": "edit", "instructions": "..."} -> regenerate with the instructions, ask again
    {"action": "reject"} -> acknowledge and stop
"""

import re
from collections import Counter
from datetime import date, timedelta

from langchain_core.messages import AIMessage
from langgraph.types import interrupt

from app.core.logging import get_logger
from app.core.weakness import company_frequency
from app.db import crud
from app.graph.context import last_human
from app.graph.state import PilotState
from app.tools.planner_tools import build_plan, write_ics
from app.tools.rag_tools import company_questions

log = get_logger(__name__)
MAX_EDITS = 3


def company_emphasis(companies: list[str]) -> str:
    """What the target companies test, measured from their retrieved questions (not guessed)."""
    parts = []
    for company in companies[:3]:
        try:
            qs = company_questions(company, k=15)["questions"]
        except Exception as exc:  # noqa: BLE001
            log.warning("No questions for %s: %s", company, exc)
            continue
        if not qs:
            continue
        freq = company_frequency(qs)
        top = ", ".join(f"{t} {f:.0%}" for t, f in sorted(freq.items(), key=lambda kv: -kv[1])[:8])
        rounds = ", ".join(r for r, _ in Counter(q["round"] for q in qs).most_common(5))
        parts.append(f"{company}: rounds seen [{rounds}]; topics {top}")
    return "; ".join(parts)


def plan_window(profile: dict, request: str, today: date | None = None) -> tuple[date, date] | None:
    """Tomorrow until the day before placement; "30-day plan" in the request overrides the length."""
    today = today or date.today()
    start = today + timedelta(days=1)
    if m := re.search(r"(\d{1,3})\s*-?\s*(day|days)\b", request.lower()):
        return start, start + timedelta(days=int(m.group(1)) - 1)
    if m := re.search(r"(\d{1,2})\s*-?\s*(week|weeks)\b", request.lower()):
        return start, start + timedelta(days=7 * int(m.group(1)) - 1)
    if profile.get("placement_date"):
        end = date.fromisoformat(str(profile["placement_date"])) - timedelta(days=1)
        return (start, end) if end >= start else None
    return None


def planner_node(state: PilotState) -> dict:
    """Generate (or regenerate after an edit) the plan and store it as pending."""
    profile = state.get("user_profile") or {}
    pending = state.get("pending_plan") or {}
    _, request = last_human(state.get("messages", []))
    window = plan_window(profile, request)
    if window is None:
        text = ("Your placement date in your profile has already passed. Update it on the Home page (Edit Profile), "
                "or ask for a plan length such as '30-day plan'." if profile.get("placement_date") else
                "I need your placement date (or a plan length such as '30-day plan') to build the schedule. "
                "Add it on the Home page (Edit Profile).")
        return {"messages": [AIMessage(name="planner", content=text)]}
    emphasis = company_emphasis(profile.get("target_companies", []))
    if pending.get("instructions"):
        emphasis += f"; Student's requested changes: {pending['instructions']}"
    reports = {k: state.get(k) for k in ("ats_report", "github_report", "coding_report")}
    result = build_plan(profile, reports, window[0], window[1], float(profile.get("hours_per_day", 3)), emphasis)
    missing = [k.replace("_report", "") for k, v in reports.items() if not v]
    return {"pending_plan": {**result, "missing": missing, "edits": pending.get("edits", 0)}}


def planner_review_node(state: PilotState) -> dict:
    """Pause for approval, then act on the student's choice."""
    pending = state.get("pending_plan")
    if not pending or "plan" not in pending:
        messages = state.get("messages", [])
        if messages and getattr(messages[-1], "name", None) == "planner":
            return {}  # the planner already explained (e.g. no placement date)
        # Always leave a reply: with none, the supervisor would see the user's message as unanswered and loop.
        return {"messages": [AIMessage(name="planner", content="I couldn't build a plan this time. Please try again.")]}
    decision = interrupt({"type": "plan_approval", "plan": pending["plan"], "summary": pending["summary"],
                          "missing_reports": pending["missing"]})
    action = (decision or {}).get("action", "reject") if isinstance(decision, dict) else str(decision)
    if action == "edit" and pending.get("edits", 0) < MAX_EDITS:
        return {"pending_plan": {"instructions": decision.get("instructions", ""), "edits": pending.get("edits", 0) + 1}}
    if action == "approve":
        return approve(state, pending)
    return {"pending_plan": None,
            "messages": [AIMessage(name="planner", content="Okay, I've discarded that plan. Ask me any time for a new one.")]}


def approve(state: PilotState, pending: dict) -> dict:
    user_id = state.get("user_id", "demo")
    plan = pending["plan"]
    ics_path = write_ics(plan, user_id)
    try:
        crud.save_plan(user_id, plan, approved=True)
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not save plan: %s", exc)
    return {"study_plan": plan, "pending_plan": None,
            "messages": [AIMessage(name="planner", content=overview(pending, str(ics_path)),
                                   additional_kwargs={"ics_path": str(ics_path)})]}


def overview(pending: dict, ics_path: str) -> str:
    """Deterministic summary of the approved plan (numbers come from Python, not the LLM)."""
    s, plan = pending["summary"], pending["plan"]
    hours = ", ".join(f"{k.replace('_', ' ')} {v} h" for k, v in sorted(s["hours_by_type"].items(), key=lambda kv: -kv[1]))
    days: dict[str, list[str]] = {}
    for t in plan:
        days.setdefault(t["date"], []).append(f"{t['start_time'][:5]} {t['title']} ({t['duration_min']} min)")
    first = "\n".join(f"- {d}: " + "; ".join(items) for d, items in list(days.items())[:3])
    text = (f"Your {s['days']}-day plan is approved and saved ({s['hours_per_day']} h/day).\n\n"
            f"Hours by category: {hours}.\nRhythm: a mock interview every 4th day and a revision day every 7th day.\n\n"
            f"First three days:\n{first}\n\nCalendar file: {ics_path}")
    if pending.get("missing"):
        text += f"\n\nNote: built without your {', '.join(pending['missing'])} report(s); share them to sharpen the plan."
    return text


def after_review(state: PilotState) -> str:
    """Loop back to regenerate on an edit; otherwise return to the supervisor."""
    pending = state.get("pending_plan") or {}
    return "planner" if pending.get("instructions") is not None and "plan" not in pending else "supervisor"
