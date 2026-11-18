"""Study-plan tools: generate_study_plan and export_ics (Part A9 #8-9).

Split of responsibilities:
- the LLM decides WHAT to study and roughly how long (TopicAllocation, prompt D11);
- Python decides WHEN: dates, time slots, a mock interview every 4th day, a revision day
  every 7th day, half days on national holidays (Calendarific, optional), and checks that no
  day exceeds hours_per_day.
"""

from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.schemas import AllocatedTopic, PlanTask, TopicAllocation
from app.tools.common import tool_error
from app.tools.holidays import holidays_between

log = get_logger(__name__)

BLOCK_MIN = 90        # longest single study block
SLOT = 15  # minutes; every session length is a multiple of this
MIN_BLOCK = 30        # don't schedule leftovers shorter than this
MOCK_MIN = 60
MOCK_EVERY = 4        # every 4th day gets a mock interview
REVISION_EVERY = 7    # every 7th day is a revision day
EXPORT_DIR = PROJECT_ROOT / "data" / "exports"


# ---------- allocation (LLM, with deterministic fallback) ----------

def default_allocation(study_hours: float, weak_topics: list[str], needs_aptitude: bool) -> TopicAllocation:
    """Rule-based allocation used when the LLM is unavailable (also makes tests deterministic)."""
    share = {"dsa": 0.6, "cs_fundamentals": 0.2, "resume": 0.05, "project": 0.1, "aptitude": 0.05 if needs_aptitude else 0}
    if not needs_aptitude:
        share["dsa"] += 0.05
    dsa_topics = weak_topics or ["arrays", "strings", "hashing", "trees", "graphs", "dynamic programming"]
    topics = [AllocatedTopic(topic=t, category="dsa", hours=study_hours * share["dsa"] / len(dsa_topics),
                             priority=5 - min(i, 3), order=i) for i, t in enumerate(dsa_topics)]
    n = len(topics)
    for i, t in enumerate(["dbms", "os", "oops", "cn"]):
        topics.append(AllocatedTopic(topic=t, category="cs_fundamentals", hours=study_hours * share["cs_fundamentals"] / 4,
                                     priority=3, order=n + i))
    topics.append(AllocatedTopic(topic="resume fixes", category="resume", hours=study_hours * share["resume"],
                                 priority=4, order=-1))
    topics.append(AllocatedTopic(topic="project polish", category="project", hours=study_hours * share["project"], priority=3,
                                 order=n + 4))
    if needs_aptitude:
        topics.append(AllocatedTopic(topic="quantitative aptitude", category="aptitude",
                                     hours=study_hours * share["aptitude"], priority=3, order=n + 5))
    return TopicAllocation(reasoning="Default allocation (LLM unavailable).",
                           category_hours={k: round(study_hours * v, 1) for k, v in share.items() if v}, topics=topics)


def llm_allocation(profile: dict, reports: dict, days: int, hours_per_day: float, study_hours: float,
                   weak_topics: list[str], company_emphasis: str) -> TopicAllocation:
    """Ask the LLM (temperature 0.3) for a TopicAllocation using prompt D11."""
    from app.core.llm import get_llm

    ats = reports.get("ats_report") or {}
    prompt = render_prompt("topic_allocation", profile=profile, days=days, hours_per_day=hours_per_day,
                           total_hours=round(study_hours, 1), weak_topics=weak_topics or "unknown (no coding report)",
                           company_emphasis=company_emphasis or "unknown",
                           resume_gaps=ats.get("missing_keywords") or "unknown (no ATS report)")
    return get_llm("agent").with_structured_output(TopicAllocation).invoke(prompt)


def scale_allocation(alloc: TopicAllocation, study_hours: float) -> list[AllocatedTopic]:
    """Rescale topic hours so they add up to exactly the study hours available (LLM sums drift).

    If a topic ends up shorter than one MIN_BLOCK session, the lowest-priority (then smallest)
    topic is dropped and the rest rescaled, so short plans focus on what matters most.
    """
    topics = [t for t in alloc.topics if t.hours > 0]
    if not topics:
        raise ValueError("Allocation has no topics with hours")
    while True:
        factor = study_hours / sum(t.hours for t in topics)
        scaled = [t.model_copy(update={"hours": t.hours * factor}) for t in topics]
        if len(scaled) == 1 or min(t.hours for t in scaled) * 60 >= MIN_BLOCK:
            break
        topics.remove(min(topics, key=lambda t: (t.priority, t.hours)))
    return sorted(scaled, key=lambda t: (t.order, -t.priority))


# ---------- scheduling (pure Python) ----------

def plan_days(start: date, end: date) -> list[date]:
    if end < start:
        raise ValueError("end_date is before start_date")
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def is_revision_day(i: int) -> bool:
    return (i + 1) % REVISION_EVERY == 0


def is_mock_day(i: int) -> bool:
    return (i + 1) % MOCK_EVERY == 0 and not is_revision_day(i)


def holiday_minutes(daily_min: int) -> int:
    """A holiday is a half day: half the usual time, on a 15-minute boundary, at least one block if possible."""
    return min(daily_min, max(MIN_BLOCK, daily_min // 2 // SLOT * SLOT))


def study_minutes_available(n_days: int, daily_min: int, holiday_index: set[int] | frozenset = frozenset()) -> int:
    """Minutes left for topics after revision days, mock-interview slots and holiday half days."""
    total = 0
    for i in range(n_days):
        if is_revision_day(i):
            continue
        if i in holiday_index:  # holidays skip the mock interview and are half days
            total += holiday_minutes(daily_min)
            continue
        total += daily_min - (min(MOCK_MIN, daily_min) if is_mock_day(i) else 0)
    return total


def _add_minutes(t: time, minutes: int) -> time:
    return (datetime.combine(date.min, t) + timedelta(minutes=minutes)).time()


def schedule(topics: list[AllocatedTopic], start: date, end: date, hours_per_day: float,
             day_start: time | None = None, holidays: dict[date, str] | None = None) -> list[PlanTask]:
    """Place topic hours into daily slots. Deterministic: same input -> same plan.

    `holidays` ({date: name}) become half days with no mock interview; revision days stay revision.
    """
    holidays = holidays or {}
    # Work in 15-minute steps so sessions start at clean times (18:00, 19:30), not 19:27.
    daily_min = int(hours_per_day * 60) // SLOT * SLOT
    day_start = day_start or (time(9, 0) if hours_per_day > 5 else time(18, 0))
    # [topic, minutes left]; topics too small for one block are skipped.
    queue = [[t, max(SLOT, round(t.hours * 60 / SLOT) * SLOT)] for t in topics if t.hours * 60 >= MIN_BLOCK]
    tasks: list[PlanTask] = []
    studied_this_week: list[str] = []

    for i, d in enumerate(plan_days(start, end)):
        holiday = holidays.get(d)
        cursor, left = day_start, holiday_minutes(daily_min) if holiday else daily_min
        first_task = len(tasks)
        if is_revision_day(i):
            topics_text = ", ".join(dict.fromkeys(studied_this_week)) or "everything so far"
            tasks.append(PlanTask(date=d, start_time=cursor, duration_min=left, title="Weekly revision", type="revision",
                                  details=f"Re-solve marked problems and revise notes: {topics_text}."))
            studied_this_week = []
        elif holiday:
            pass  # half day of topics below, no mock interview
        elif is_mock_day(i):
            mins = min(MOCK_MIN, daily_min)
            tasks.append(PlanTask(date=d, start_time=cursor, duration_min=mins, title="Mock interview", type="mock_interview",
                                  details="Run a PlacementPilot mock interview for your target company and review the feedback."))
            cursor, left = _add_minutes(cursor, mins), left - mins
        while left >= MIN_BLOCK and queue and not is_revision_day(i):
            topic, remaining = queue[0]
            mins = min(BLOCK_MIN, remaining, left)  # always >= MIN_BLOCK here
            tasks.append(PlanTask(date=d, start_time=cursor, duration_min=mins, title=topic.topic.title(),
                                  type=topic.category, details=_details(topic), resource=topic.resource_hint or None))
            studied_this_week.append(topic.topic)
            cursor, left = _add_minutes(cursor, mins), left - mins
            queue[0][1] -= mins
            if queue[0][1] < MIN_BLOCK:
                queue.pop(0)
        if holiday and len(tasks) > first_task:  # say why the day is short
            tasks[first_task].details = f"{holiday} (holiday), so a lighter day. {tasks[first_task].details}"
    validate_plan(tasks, hours_per_day)
    return tasks


def _details(topic: AllocatedTopic) -> str:
    if topic.category == "dsa":
        return f"Learn the core pattern for {topic.topic}, then solve 3-4 problems (easy -> medium)."
    if topic.category == "cs_fundamentals":
        return f"Revise {topic.topic.upper()} concepts and answer 10 common interview questions aloud."
    return f"Work on {topic.topic}."


def validate_plan(tasks: list[PlanTask], hours_per_day: float) -> None:
    """Raise if any day's total exceeds hours_per_day (the guarantee promised in F5)."""
    per_day: dict[date, int] = {}
    for t in tasks:
        per_day[t.date] = per_day.get(t.date, 0) + t.duration_min
    over = {d: m for d, m in per_day.items() if m > hours_per_day * 60}
    if over:
        raise ValueError(f"Plan exceeds {hours_per_day} h/day on {sorted(over)[:3]}")


def build_plan(profile: dict, reports: dict, start_date: date, end_date: date, hours_per_day: float,
               company_emphasis: str = "", use_llm: bool = True) -> dict:
    """Allocation + scheduling. Returns {"plan": [...], "allocation": {...}, "summary": {...}}."""
    days = plan_days(start_date, end_date)
    holidays = holidays_between(start_date, end_date)
    holiday_index = {i for i, d in enumerate(days) if d in holidays}
    daily_min = int(hours_per_day * 60) // SLOT * SLOT
    study_hours = study_minutes_available(len(days), daily_min, holiday_index) / 60
    weak = [w["topic"] for w in (reports.get("coding_report") or {}).get("weak_topics", [])]
    needs_aptitude = "aptitude" in company_emphasis.lower() or not company_emphasis
    alloc = None
    if use_llm:
        try:
            alloc = llm_allocation(profile, reports, len(days), hours_per_day, study_hours, weak, company_emphasis)
        except Exception as exc:  # noqa: BLE001
            log.warning("LLM allocation failed (%s); using default allocation.", exc)
    alloc = alloc or default_allocation(study_hours, weak, needs_aptitude)
    tasks = schedule(scale_allocation(alloc, study_hours), start_date, end_date, hours_per_day, holidays=holidays)
    hours_by_type: dict[str, float] = {}
    for t in tasks:
        hours_by_type[t.type] = round(hours_by_type.get(t.type, 0) + t.duration_min / 60, 1)
    return {"plan": [t.model_dump(mode="json") for t in tasks], "allocation": alloc.model_dump(),
            "summary": {"days": len(days), "hours_per_day": hours_per_day, "hours_by_type": hours_by_type,
                        "tasks": len(tasks),
                        "holidays": [{"date": d.isoformat(), "name": n} for d, n in sorted(holidays.items())]}}


# ---------- ICS export ----------

def write_ics(plan: list[dict], user_id: str, export_dir: Path = EXPORT_DIR) -> Path:
    """Write the plan as an .ics calendar in the configured timezone (Asia/Kolkata by default)."""
    from ics import Calendar, Event

    tz = ZoneInfo(get_settings().timezone)
    cal = Calendar()
    for raw in plan:
        task = PlanTask(**raw)
        begin = datetime.combine(task.date, task.start_time, tzinfo=tz)
        ev = Event(name=f"[{task.type}] {task.title}", begin=begin, end=begin + timedelta(minutes=task.duration_min),
                   description=task.details + (f"\nResource: {task.resource}" if task.resource else ""))
        cal.events.add(ev)
    out = export_dir / user_id / "plan.ics"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(cal.serialize(), encoding="utf-8")
    return out


# ---------- LangChain tools ----------

class StudyPlanArgs(BaseModel):
    profile: dict = Field(description="student profile (targets, placement_date, hours_per_day)")
    reports: dict = Field(default_factory=dict, description="{ats_report, github_report, coding_report}, any may be missing")
    start_date: date
    end_date: date = Field(description="last study day, usually the day before placement")
    hours_per_day: float = Field(gt=0, le=16)
    company_emphasis: str = Field(default="", description="what the target companies test, from the knowledge base")


@tool("generate_study_plan", args_schema=StudyPlanArgs)
def generate_study_plan(profile: dict, start_date: date, end_date: date, hours_per_day: float,
                        reports: dict | None = None, company_emphasis: str = "") -> dict:
    """Create a day-by-day study plan. The LLM allocates hours to topics; Python assigns dates and times,
    adds a mock interview every 4th day and a revision day every 7th day, and keeps each day within
    hours_per_day. Returns {plan: [PlanTask], allocation, summary}."""
    try:
        if (end_date - start_date).days > 365:
            return tool_error("The plan would be longer than a year.", "Check the placement date.")
        return build_plan(profile, reports or {}, start_date, end_date, hours_per_day, company_emphasis)
    except ValueError as exc:
        return tool_error(str(exc), "Check the dates and hours per day.")
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Plan generation failed: {exc}", "Try again; if it repeats, check the LLM key.")


class ExportArgs(BaseModel):
    plan: list[dict] = Field(description="list of PlanTask dicts")
    user_id: str


@tool("export_ics", args_schema=ExportArgs)
def export_ics(plan: list[dict], user_id: str) -> dict:
    """Export an approved study plan to an .ics calendar file. Returns {file_path}."""
    if not plan:
        return tool_error("The plan is empty.", "Generate a plan first.")
    try:
        return {"file_path": str(write_ics(plan, user_id)), "events": len(plan)}
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"ICS export failed: {exc}", "Check the plan format.")
