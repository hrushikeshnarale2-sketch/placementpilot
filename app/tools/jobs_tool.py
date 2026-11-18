"""search_live_jobs tool: current job postings from the Adzuna job-board API (India by default).

Adzuna aggregates postings from many job boards. Its search endpoint returns only a snippet of each
description, so postings are for discovery ("who is hiring for this role right now?") and a link to
the full ad; the ATS score still needs the full JD (stored in the knowledge base, or pasted).
Responses are cached for 6 hours, like the other external APIs, to stay inside the free quota.
"""

import functools
import json
import re
from datetime import datetime

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.cache import cached
from app.core.config import PROJECT_ROOT, get_settings
from app.tools.common import HTTPError, request_json, tool_error

API = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"
MAX_RESULTS = 20
NO_KEYS_HINT = "Add ADZUNA_APP_ID and ADZUNA_APP_KEY to .env (free at developer.adzuna.com) and restart the API."


def _clean(text: str | None) -> str:
    """Adzuna snippets can carry <strong> highlight tags; keep plain text only."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or "")).strip()


def normalise(result: dict) -> dict:
    """One Adzuna result -> the small shape the agent and the page use."""
    created = result.get("created") or ""
    return {
        "title": _clean(result.get("title")),
        "company": _clean((result.get("company") or {}).get("display_name")),
        "location": _clean((result.get("location") or {}).get("display_name")),
        "url": result.get("redirect_url", ""),
        "posted": created[:10],
        "salary_min": result.get("salary_min"),
        "salary_max": result.get("salary_max"),
        "salary_predicted": str(result.get("salary_is_predicted", "0")) == "1",
        "snippet": _clean(result.get("description"))[:400],
    }


@cached()
def adzuna_search(what: str, where: str, country: str, results: int) -> dict:
    """One search call (cached). Errors come back as {"error": ...} so they are not cached."""
    settings = get_settings()
    params = {"app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key, "what": what,
              "results_per_page": results, "content-type": "application/json"}  # default order is relevance
    if where:
        params["where"] = where
    try:
        return request_json("GET", API.format(country=country), params=params)
    except HTTPError as exc:
        return {"error": str(exc), "status": exc.status}


@functools.cache
def _aliases() -> dict[str, str]:
    path = PROJECT_ROOT / "data" / "company_aliases.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def canonical(name: str) -> str:
    """'Tata Consultancy Services Ltd' -> 'tcs', using data/company_aliases.json (longest alias wins)."""
    low = re.sub(r"[^a-z0-9 ]+", " ", name.lower())
    low = re.sub(r"\b(pvt|private|ltd|limited|inc|llp|india|technologies)\b", " ", low)
    low = re.sub(r"\s+", " ", low).strip()
    if low in _aliases():
        return _aliases()[low].lower()
    hits = [a for a in _aliases() if re.search(rf"\b{re.escape(a)}\b", low)]
    return _aliases()[max(hits, key=len)].lower() if hits else low


def same_company(name: str, company: str) -> bool:
    """True when a posting's employer is the company the student picked ('Infosys Limited' is 'Infosys')."""
    if not company:
        return True
    want, got = canonical(company), canonical(name)
    return bool(got) and (want == got or want in got)


ROLE_WORDS = {"sde": {"software", "developer", "engineer", "sde"}, "swe": {"software", "engineer", "swe"},
              "ml": {"ml", "machine", "learning"}, "ai": {"ai", "machine", "learning"}}
IGNORED = {"senior", "junior", "lead", "the", "and", "for", "intern", "trainee", "associate", "graduate", "fresher"}


def matches_role(title: str, role: str) -> bool:
    """A posting fits when its title shares a real word with the role ("Software Engineer" vs "Java Developer"
    shares nothing, "Associate Software Engineer" does). Keeps "Senior Product Manager" out of an SDE search."""
    words = {w for w in re.findall(r"[a-z]+", role.lower()) if w not in IGNORED and (len(w) > 2 or w in ROLE_WORDS)}
    wanted = set().union(*(ROLE_WORDS.get(w, {w}) for w in words)) if words else set()
    return not wanted or bool(wanted & set(re.findall(r"[a-z]+", title.lower())))


def relevant(jobs: list[dict], role: str) -> list[dict]:
    """Postings whose title fits the role; all of them if none do (better something than nothing)."""
    fitting = [j for j in jobs if matches_role(j["title"], role)]
    return fitting or jobs


def live_jobs(role: str, company: str | None = None, location: str | None = None, n: int = 10) -> dict:
    """Current postings for a role, preferring the given company. Returns the tool's error shape on failure."""
    settings = get_settings()
    if not (settings.adzuna_app_id and settings.adzuna_app_key):
        return tool_error("Live job search is not set up.", NO_KEYS_HINT)
    what = " ".join(filter(None, [role, company])).strip()
    data = adzuna_search(what, (location or "").strip(), settings.adzuna_country, MAX_RESULTS)
    if "error" in data:
        bad_key = data.get("status") in (401, 403)
        return tool_error(f"Adzuna search failed: {data['error']}",
                          NO_KEYS_HINT if bad_key else "Try again in a minute, or paste a JD instead.")
    jobs = relevant([normalise(r) for r in data.get("results", [])], role)
    at_company = [j for j in jobs if company and same_company(j["company"], company)]
    note = ""
    if company and not at_company:
        # Postings for the role elsewhere are still useful; say plainly that the company itself had none.
        data = adzuna_search(role, (location or "").strip(), settings.adzuna_country, MAX_RESULTS)
        jobs = relevant([normalise(r) for r in data.get("results", [])], role) if "error" not in data else []
        note = f"No live {role} postings from {company} right now; these are from other companies."
    elif company:
        jobs = at_company
    return {"jobs": jobs[:n], "count": data.get("count", len(jobs)) if "error" not in data else len(jobs),
            "query": what, "note": note, "source": "Adzuna", "fetched": datetime.now().strftime("%Y-%m-%d"),
            "description_note": "Adzuna gives only a snippet of each description; open the link for the full JD."}


class LiveJobsArgs(BaseModel):
    role: str = Field(description="role title, e.g. 'Software Engineer' or 'Data Analyst'")
    company: str | None = Field(default=None, description="company to prefer, e.g. 'Infosys'")
    location: str | None = Field(default=None, description="city, e.g. 'Bangalore'")


@tool("search_live_jobs", args_schema=LiveJobsArgs)
def search_live_jobs(role: str, company: str | None = None, location: str | None = None) -> dict:
    """Find job postings that are open right now (Adzuna, India) for a role, preferring one company.
    Use when the student asks who is hiring, for current openings, or for a real posting to target.
    Returns up to 10 {title, company, location, url, posted, salary_min, salary_max, snippet}.
    Snippets are short: for an ATS score use retrieve_jd or a pasted JD, not a snippet."""
    if not role or not role.strip():
        return tool_error("Give a role to search for.", "Ask which role the student is targeting.")
    try:
        return live_jobs(role.strip(), company, location)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Live job search failed: {exc}", "Try again later, or paste a JD instead.")
