from datetime import date, timedelta

from app.core.schemas import AllocatedTopic, TopicAllocation
from app.tools import planner_tools as pt

START = date(2026, 11, 3)


def test_build_plan_without_llm_respects_hours_and_rhythm():
    out = pt.build_plan({}, {"coding_report": {"weak_topics": [{"topic": "graphs"}, {"topic": "dynamic programming"}]}},
                        START, START + timedelta(days=13), 3, use_llm=False)
    plan = out["plan"]
    per_day: dict[str, int] = {}
    for t in plan:
        per_day[t["date"]] = per_day.get(t["date"], 0) + t["duration_min"]
    assert max(per_day.values()) <= 180
    revision_days = sorted({t["date"] for t in plan if t["type"] == "revision"})
    assert revision_days == [str(START + timedelta(days=6)), str(START + timedelta(days=13))]
    mock_days = sorted({t["date"] for t in plan if t["type"] == "mock_interview"})
    assert mock_days == [str(START + timedelta(days=3)), str(START + timedelta(days=7)), str(START + timedelta(days=11))]
    assert plan[0]["title"] == "Resume Fixes"  # order 0 first
    assert any(t["title"] == "Graphs" for t in plan)


def test_plan_is_deterministic():
    a = pt.build_plan({}, {}, START, START + timedelta(days=9), 2, use_llm=False)
    b = pt.build_plan({}, {}, START, START + timedelta(days=9), 2, use_llm=False)
    assert a["plan"] == b["plan"]


def test_llm_allocation_is_rescaled(fake_llm):
    fake_llm(TopicAllocation(topics=[AllocatedTopic(topic="trees", category="dsa", hours=100, order=0),
                                     AllocatedTopic(topic="dbms", category="cs_fundamentals", hours=100, order=1)]))
    out = pt.build_plan({}, {}, START, START + timedelta(days=2), 2)
    total = sum(t["duration_min"] for t in out["plan"])
    assert total == 3 * 120 and {t["title"] for t in out["plan"]} == {"Trees", "Dbms"}


def test_tool_rejects_bad_dates(fake_llm):
    fake_llm(RuntimeError("x"))
    out = pt.generate_study_plan.invoke({"profile": {}, "start_date": "2026-11-10", "end_date": "2026-11-01",
                                         "hours_per_day": 2})
    assert "error" in out


def test_validate_plan_catches_overflow():
    tasks = pt.schedule([AllocatedTopic(topic="x", category="dsa", hours=5)], START, START, 1)
    assert sum(t.duration_min for t in tasks) <= 60


def test_export_ics(tmp_path):
    plan = pt.build_plan({}, {}, START, START + timedelta(days=1), 1, use_llm=False)["plan"]
    path = pt.write_ics(plan, "u1", export_dir=tmp_path)
    text = path.read_text()
    assert plan and text.count("BEGIN:VEVENT") == len(plan)
    first = pt.PlanTask(**plan[0])
    # 18:00 IST is 12:30 UTC; ics writes times in UTC
    assert f"{first.date:%Y%m%d}T123000Z" in text


def test_export_ics_tool_empty_plan():
    assert "error" in pt.export_ics.invoke({"plan": [], "user_id": "u1"})


def test_holidays_are_half_days_without_mock(monkeypatch):
    """A national holiday on a mock day becomes a half day of topics with a note; other days are unchanged."""
    mock_day, revision_day = START + timedelta(days=3), START + timedelta(days=6)
    monkeypatch.setattr(pt, "holidays_between", lambda s, e: {mock_day: "Diwali", revision_day: "Guru Nanak Jayanti"})
    out = pt.build_plan({}, {}, START, START + timedelta(days=9), 3, use_llm=False)
    on = lambda d: [t for t in out["plan"] if t["date"] == str(d)]  # noqa: E731
    assert sum(t["duration_min"] for t in on(mock_day)) == 90
    assert all(t["type"] != "mock_interview" for t in on(mock_day))
    assert on(mock_day)[0]["details"].startswith("Diwali (holiday)")
    assert [(t["type"], t["duration_min"]) for t in on(revision_day)] == [("revision", 90)]
    assert 90 < sum(t["duration_min"] for t in on(START)) <= 180  # ordinary days keep their full time
    assert out["summary"]["holidays"][0] == {"date": str(mock_day), "name": "Diwali"}


def test_no_holidays_without_key():
    from app.tools.holidays import holidays_between

    assert holidays_between(START, START + timedelta(days=30)) == {}
