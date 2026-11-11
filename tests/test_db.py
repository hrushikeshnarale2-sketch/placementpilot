from datetime import date

import pytest

from app.core.schemas import Profile
from app.db import crud
from app.tools.calendar_tools import create_calendar_events
from app.tools.progress_tools import get_progress, save_progress


@pytest.fixture
def profile():
    return Profile(user_id="u1", name="Asha", branch="CSE", grad_year=2026, target_companies=["TCS"],
                   target_roles=["SDE"], placement_date=date(2026, 12, 15), leetcode_username="asha")


def test_full_round_trip(profile):
    crud.upsert_profile(profile)
    assert crud.get_profile("u1")["target_companies"] == ["TCS"]
    crud.upsert_profile(profile.model_copy(update={"hours_per_day": 5}))
    assert crud.get_profile("u1")["hours_per_day"] == 5

    rid = crud.add_resume("u1", "data/uploads/u1/r.pdf", {"name": "Asha"})
    assert crud.latest_resume("u1")["id"] == rid

    crud.add_report("u1", "ats", {"score": 61})
    crud.add_report("u1", "ats", {"score": 74})
    assert [r["data"]["score"] for r in crud.list_reports("u1", "ats")] == [61, 74]
    with pytest.raises(ValueError):
        crud.add_report("u1", "bogus", {})
    crud.add_report("u1", "coding", {"weak_topics": []})
    assert crud.latest_reports("u1") == {"ats_report": {"score": 74}, "coding_report": {"weak_topics": []}}

    pid = crud.save_plan("u1", [{"title": "Graphs", "done": True}, {"title": "DP", "done": False}])
    crud.set_plan_approved(pid)
    assert crud.latest_plan("u1", approved_only=True)["id"] == pid

    sid = crud.start_interview("u1", "TCS", "technical", "company_specific")
    crud.add_answer(sid, "Q1", "A1", {"overall": 3.5})
    crud.finish_interview(sid, {"average": 3.5})
    sessions = crud.list_interviews("u1")
    assert sessions[0]["answers"][0]["grade"]["overall"] == 3.5 and sessions[0]["ended_at"]


def test_progress_tools(profile):
    crud.upsert_profile(profile)
    assert save_progress.invoke({"user_id": "u1", "kind": "ats", "payload": {"score": 70}})["saved"]
    assert save_progress.invoke({"user_id": "u1", "kind": "plan", "payload": [{"title": "x", "done": True}]})["saved"]
    assert "error" in save_progress.invoke({"user_id": "u1", "kind": "coding", "payload": {"error": "x"}})
    assert "error" in save_progress.invoke({"user_id": "u1", "kind": "plan", "payload": {"not": "a list"}})
    out = get_progress.invoke({"user_id": "u1"})
    assert out["ats_history"][0]["score"] == 70 and out["plan_completion"] == 1.0
    assert out["latest_ats"] == {"score": 70} and out["latest_github"] is None


def test_calendar_off_by_default():
    out = create_calendar_events.invoke({"plan": [{"x": 1}], "user_id": "u1"})
    assert "turned off" in out["error"]
