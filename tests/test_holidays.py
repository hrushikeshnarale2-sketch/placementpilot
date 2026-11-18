"""Calendarific holidays: parsing, date range, and graceful failure."""

from datetime import date

import httpx
import pytest
import respx

from app.core.config import get_settings
from app.tools.holidays import API, holidays_between


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("CALENDARIFIC_API_KEY", "k")
    get_settings.cache_clear()


def payload(*days):
    return {"meta": {"code": 200}, "response": {"holidays": [
        {"name": n, "date": {"iso": iso}, "type": ["National holiday"]} for iso, n in days]}}


@respx.mock
def test_holidays_in_range_across_years():
    route = respx.get(API).mock(side_effect=lambda req: httpx.Response(200, json=payload(
        ("2026-12-25", "Christmas"), ("2026-10-02T00:00:00+05:30", "Gandhi Jayanti"))
        if req.url.params["year"] == "2026" else payload(("2027-01-26", "Republic Day"), ("2027-03-01", "Later"))))
    got = holidays_between(date(2026, 11, 1), date(2027, 2, 1))
    assert got == {date(2026, 12, 25): "Christmas", date(2027, 1, 26): "Republic Day"}
    assert route.call_count == 2 and route.calls[0].request.url.params["country"] == "IN"


@respx.mock
def test_api_failure_means_no_holidays_not_a_crash():
    respx.get(API).mock(return_value=httpx.Response(401, json={"meta": {"code": 401}}))
    assert holidays_between(date(2026, 11, 1), date(2026, 12, 31)) == {}
