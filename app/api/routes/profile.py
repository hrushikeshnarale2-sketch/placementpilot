"""Profile endpoints (Part A4 F1)."""

import json
from functools import lru_cache

from fastapi import APIRouter, HTTPException

from app.api import auth
from app.core.config import PROJECT_ROOT
from app.core.schemas import Profile
from app.db import crud

router = APIRouter(tags=["profile"])


@router.post("/profile")
def save_profile(profile: Profile, account: dict | None = auth.Account) -> dict:
    """Create or update a student's profile."""
    auth.own(account, profile.user_id)
    return crud.upsert_profile(profile)


@router.get("/profile/{user_id}")
def read_profile(user_id: str, account: dict | None = auth.Account) -> dict:
    auth.own(account, user_id, read=True)
    profile = crud.get_profile(user_id)
    if profile is None:
        raise HTTPException(404, f"No profile for '{user_id}'. Create one with POST /profile.")
    return profile


@lru_cache(maxsize=1)
def _companies() -> list[str]:
    path = PROJECT_ROOT / "data" / "company_aliases.json"
    names = set(json.loads(path.read_text(encoding="utf-8")).values()) if path.exists() else set()
    return sorted(names - {"Generic"}, key=str.lower)


@router.get("/companies")
def companies() -> list[str]:
    """Company names the knowledge base knows, for autocomplete in the forms."""
    return _companies()
