"""search_live_jobs (Adzuna): success, company preference, missing keys, API failure."""

import httpx
import pytest
import respx

from app.core.config import get_settings
from app.tools import jobs_tool
from app.tools.jobs_tool import live_jobs, same_company, search_live_jobs

URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"


def posting(title, company, **extra):
    return {"title": f"<strong>{title}</strong>", "company": {"display_name": company},
            "location": {"display_name": "Bengaluru, Karnataka"}, "redirect_url": "https://www.adzuna.in/x",
            "created": "2026-11-10T08:00:00Z", "description": "Build <strong>APIs</strong> in Java", **extra}


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "key")
    get_settings.cache_clear()


@respx.mock
def test_prefers_the_named_company_and_cleans_text():
    respx.get(URL).mock(return_value=httpx.Response(200, json={"count": 2, "results": [
        posting("Software Engineer", "Wipro"),
        posting("Software Engineer", "Tata Consultancy Services Ltd", salary_min=600000, salary_is_predicted="0")]}))
    result = search_live_jobs.invoke({"role": "Software Engineer", "company": "TCS"})
    assert [j["company"] for j in result["jobs"]] == ["Tata Consultancy Services Ltd"]
    job = result["jobs"][0]
    assert job["title"] == "Software Engineer" and job["snippet"] == "Build APIs in Java"
    assert job["posted"] == "2026-11-10" and job["salary_min"] == 600000 and not job["salary_predicted"]
    assert result["note"] == ""
    assert respx.calls[0].request.url.params["what"] == "Software Engineer TCS"


@respx.mock
def test_falls_back_to_other_companies_and_says_so():
    respx.get(URL).mock(return_value=httpx.Response(200, json={"count": 1, "results": [posting("SDE", "Wipro")]}))
    result = live_jobs("SDE", "Zoho")
    assert [j["company"] for j in result["jobs"]] == ["Wipro"]
    assert "No live SDE postings from Zoho" in result["note"]


def test_missing_keys_give_a_hint(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_KEY", "")
    get_settings.cache_clear()
    result = search_live_jobs.invoke({"role": "Data Analyst"})
    assert result["error"] and "ADZUNA_APP_KEY" in result["hint"]


@respx.mock
def test_bad_key_and_server_errors_are_reported_not_raised():
    respx.get(URL).mock(return_value=httpx.Response(401, json={}))
    bad = search_live_jobs.invoke({"role": "SDE"})
    assert "401" in bad["error"] and "ADZUNA_APP_ID" in bad["hint"]
    respx.get(URL).mock(return_value=httpx.Response(503))
    down = search_live_jobs.invoke({"role": "Data Analyst"})
    assert "error" in down and "paste a JD" in down["hint"]


def test_blank_role_is_rejected():
    assert "error" in search_live_jobs.invoke({"role": "  "})


def test_company_matching_uses_aliases():
    assert same_company("Tata Consultancy Services Ltd", "TCS")
    assert same_company("Infosys Limited", "Infosys")
    assert not same_company("Wipro", "Infosys")
    assert jobs_tool.canonical("Amazon Development Centre India Pvt Ltd") == "amazon"


def test_titles_must_fit_the_role():
    assert jobs_tool.matches_role("Associate Software Engineer", "Software Engineer")
    assert not jobs_tool.matches_role("Senior Product Manager, AI", "Software Engineer")
    assert jobs_tool.matches_role("Java Developer", "SDE")
    jobs = [{"title": "Senior Product Manager"}, {"title": "Backend Software Engineer"}]
    assert jobs_tool.relevant(jobs, "Software Engineer") == [{"title": "Backend Software Engineer"}]
    assert jobs_tool.relevant([{"title": "Chef"}], "Software Engineer") == [{"title": "Chef"}]
