"""create_calendar_events tool (Part A9 #10), off unless ENABLE_GOOGLE_CALENDAR=true.

Only reachable after the student approves the plan (LangGraph interrupt in Phase 7).
OAuth: the first run opens a browser for consent and stores the token in
data/tokens/{user_id}.json; later runs reuse and refresh it.
"""

from datetime import datetime, timedelta
from pathlib import Path

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.config import PROJECT_ROOT, get_settings
from app.core.schemas import PlanTask
from app.tools.common import tool_error

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
TOKEN_DIR = PROJECT_ROOT / "data" / "tokens"


def _credentials(user_id: str):
    """Load or create OAuth credentials for this user (libraries imported lazily: optional feature)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    token_path: Path = TOKEN_DIR / f"{user_id}.json"
    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES) if token_path.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        secrets = get_settings().path(get_settings().google_client_secrets_file)
        creds = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES).run_local_server(port=0)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def insert_events(plan: list[dict], user_id: str) -> dict:
    from googleapiclient.discovery import build

    tz = get_settings().timezone
    service = build("calendar", "v3", credentials=_credentials(user_id))
    links = []
    for raw in plan:
        task = PlanTask(**raw)
        begin = datetime.combine(task.date, task.start_time)
        body = {"summary": f"[{task.type}] {task.title}", "description": task.details,
                "start": {"dateTime": begin.isoformat(), "timeZone": tz},
                "end": {"dateTime": (begin + timedelta(minutes=task.duration_min)).isoformat(), "timeZone": tz}}
        links.append(service.events().insert(calendarId="primary", body=body).execute().get("htmlLink"))
    return {"created": len(links), "links": links[:5]}


class CalendarArgs(BaseModel):
    plan: list[dict] = Field(description="approved list of PlanTask dicts")
    user_id: str


@tool("create_calendar_events", args_schema=CalendarArgs)
def create_calendar_events(plan: list[dict], user_id: str) -> dict:
    """Add an APPROVED study plan to the student's Google Calendar. Only use after the student approved the plan."""
    if not get_settings().enable_google_calendar:
        return tool_error("Google Calendar is turned off.", "Download the .ics file instead, or set ENABLE_GOOGLE_CALENDAR=true.")
    if not plan:
        return tool_error("The plan is empty.", "Generate and approve a plan first.")
    try:
        return insert_events(plan, user_id)
    except FileNotFoundError:
        return tool_error("Google OAuth client file not found.", "Download credentials.json from Google Cloud Console.")
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Calendar sync failed: {exc}", "Use the .ics download instead.")
