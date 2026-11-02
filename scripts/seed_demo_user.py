"""Create the demo profile used in the README walkthrough.

    python scripts/seed_demo_user.py
Target: Amazon SDE, placement 45 days from today, 3 hours per day.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.schemas import Profile  # noqa: E402
from app.db import crud  # noqa: E402

DEMO = Profile(
    user_id="demo", name="Demo Student", branch="CSE", grad_year=2027,
    target_companies=["Amazon", "TCS"], target_roles=["SDE"],
    placement_date=date.today() + timedelta(days=45), hours_per_day=3.0,
    github_username="octocat", leetcode_username=None, codeforces_handle=None,
)

if __name__ == "__main__":
    saved = crud.upsert_profile(DEMO)
    print(f"Demo profile saved for user_id='{saved['user_id']}', placement on {saved['placement_date']}.")
