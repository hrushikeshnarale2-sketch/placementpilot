"""Indian national holidays from the Calendarific API, so study plans go lighter on those days.

Optional: without CALENDARIFIC_API_KEY the planner simply has no holidays. The free plan allows
500 requests a month, so each year's list is cached for a week (one call covers a whole year).
"""

from datetime import date

from app.core.cache import cached
from app.core.config import get_settings
from app.core.logging import get_logger
from app.tools.common import HTTPError, request_json

log = get_logger(__name__)

API = "https://calendarific.com/api/v2/holidays"
WEEK = 7 * 24 * 3600


@cached(ttl=WEEK)
def year_holidays(year: int, country: str) -> dict:
    """{"holidays": {iso_date: name}} for one year (cached), or {"error": ...} (not cached)."""
    params = {"api_key": get_settings().calendarific_api_key, "country": country, "year": year, "type": "national"}
    try:
        data = request_json("GET", API, params=params)
    except HTTPError as exc:
        return {"error": str(exc), "status": exc.status}
    found: dict[str, str] = {}
    for h in (data.get("response") or {}).get("holidays", []):
        iso = ((h.get("date") or {}).get("iso") or "")[:10]  # "2026-10-20" or "2026-10-20T00:00:00+05:30"
        if iso and h.get("name"):
            found.setdefault(iso, h["name"])  # two holidays on one day: keep the first name
    return {"holidays": found}


def holidays_between(start: date, end: date) -> dict[date, str]:
    """National holidays in [start, end]. Empty when the key is missing or the API fails (never raises)."""
    settings = get_settings()
    if not settings.calendarific_api_key or end < start:
        return {}
    out: dict[date, str] = {}
    for year in range(start.year, end.year + 1):
        try:
            data = year_holidays(year, settings.calendarific_country)
        except Exception as exc:  # noqa: BLE001  (network down: plan without holidays)
            log.warning("Holiday lookup failed for %s: %s", year, exc)
            continue
        if "error" in data:
            log.warning("Holiday lookup failed for %s: %s", year, data["error"])
            continue
        for iso, name in data["holidays"].items():
            d = date.fromisoformat(iso)
            if start <= d <= end:
                out[d] = name
    return out
