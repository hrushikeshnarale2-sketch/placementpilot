"""Profile endpoints (Part A4 F1)."""

from fastapi import APIRouter, HTTPException

from app.core.schemas import Profile
from app.db import crud

router = APIRouter(tags=["profile"])


@router.post("/profile")
def save_profile(profile: Profile) -> dict:
    """Create or update a student's profile."""
    return crud.upsert_profile(profile)


@router.get("/profile/{user_id}")
def read_profile(user_id: str) -> dict:
    profile = crud.get_profile(user_id)
    if profile is None:
        raise HTTPException(404, f"No profile for '{user_id}'. Create one with POST /profile.")
    return profile
