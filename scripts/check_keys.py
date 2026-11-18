"""Check the optional API keys in .env actually work, without printing them.

Usage:  python scripts/check_keys.py
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.tools.holidays import holidays_between  # noqa: E402
from app.tools.jobs_tool import live_jobs  # noqa: E402


def main() -> None:
    s = get_settings()
    print("ADZUNA_APP_ID set:       ", bool(s.adzuna_app_id))
    print("ADZUNA_APP_KEY set:      ", bool(s.adzuna_app_key))
    print("CALENDARIFIC_API_KEY set:", bool(s.calendarific_api_key))

    r = live_jobs("Software Engineer", "TCS")
    if "error" in r:
        print("Adzuna: FAILED -", r["error"], "|", r["hint"])
    elif r["jobs"]:
        j = r["jobs"][0]
        print(f"Adzuna: OK - {len(r['jobs'])} jobs, e.g. {j['title']} at {j['company']} ({j['location']})")
        if r["note"]:
            print("        ", r["note"])
    else:
        print("Adzuna: OK, but no jobs came back for this search")

    year = date.today().year
    h = holidays_between(date(year, 1, 1), date(year, 12, 31))
    if h:
        print(f"Calendarific: OK - {len(h)} national holidays in {year} for country {s.calendarific_country}:")
        for d, name in sorted(h.items()):
            print(f"   {d}  {name}")
    else:
        print("Calendarific: no holidays - key missing or rejected (see the API log line above, if any)")


if __name__ == "__main__":
    main()
