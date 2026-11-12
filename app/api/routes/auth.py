"""Sign up, sign in, sign out, and the teacher's list of students."""

import hmac
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.api import auth
from app.api.ratelimit import RateLimiter
from app.core.config import get_settings
from app.db import crud
from app.tools.progress_tools import progress_summary

router = APIRouter(tags=["accounts"])
login_limiter = RateLimiter(limit=8, window_s=60)  # slows down password guessing


class SignUp(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=254)
    password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)
    role: Literal["student", "teacher"] = "student"
    teacher_code: str | None = Field(default=None, max_length=200)


class SignIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


def _public(account: dict) -> dict:
    return {"auth": True, **{k: account[k] for k in ("user_id", "name", "email", "role")}}


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/auth/signup")
def sign_up(body: SignUp, request: Request, response: Response) -> dict:
    """Create a student account, or a teacher account when the teacher code matches."""
    login_limiter.check("signup:" + _client(request))
    email = body.email.strip().lower()
    if not auth.EMAIL.match(email):
        raise HTTPException(400, "Enter a valid email address.")
    if body.role == "teacher":
        code = get_settings().teacher_code
        if not code:
            raise HTTPException(403, "Teacher sign-up is switched off on this site.")
        if not hmac.compare_digest((body.teacher_code or "").encode(), code.encode()):
            raise HTTPException(403, "That teacher code is not right.")
    account = crud.create_account(email, body.name.strip(), auth.hash_password(body.password), body.role,
                                  auth.new_user_id(email))
    if account is None:
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    auth.start_session(response, account["id"])
    return _public(account)


@router.post("/auth/login")
def sign_in(body: SignIn, request: Request, response: Response) -> dict:
    email = body.email.strip().lower()
    login_limiter.check("login:" + email)
    login_limiter.check("login-ip:" + _client(request))
    account = crud.account_by_email(email)
    # Same message for "no such email" and "wrong password", so the form cannot be used to list accounts.
    if account is None or not auth.verify_password(body.password, account["password_hash"]):
        raise HTTPException(401, "Email or password is not right.")
    auth.start_session(response, account["id"])
    return _public(account)


@router.post("/auth/logout")
def sign_out(request: Request, response: Response) -> dict:
    auth.end_session(request, response)
    return {"ok": True}


@router.post("/auth/password")
def change_password(body: PasswordChange, request: Request, account: dict | None = auth.Account) -> dict:
    """Change the password. Other devices are signed out; this one stays signed in."""
    if account is None:
        raise HTTPException(400, "Logins are switched off on this server.")
    login_limiter.check("password:" + account["email"])
    if not auth.verify_password(body.current_password, account["password_hash"]):
        raise HTTPException(403, "Your current password is not right.")
    if body.new_password == body.current_password:
        raise HTTPException(400, "Pick a new password that is different from the current one.")
    crud.set_password(account["id"], auth.hash_password(body.new_password))
    signed_out = crud.delete_other_sessions(account["id"], keep_token_hash=auth.session_hash(request))
    return {"ok": True, "other_sessions_signed_out": signed_out}


@router.post("/auth/logout-all")
def sign_out_everywhere(request: Request, response: Response, account: dict | None = auth.Account) -> dict:
    """Sign out on every device, including this one."""
    if account is None:
        raise HTTPException(400, "Logins are switched off on this server.")
    crud.delete_other_sessions(account["id"], keep_token_hash=None)
    auth.end_session(request, response)
    return {"ok": True}


@router.get("/auth/me")
def me(account: dict | None = auth.Account) -> dict:
    """Who is signed in. `{"auth": false}` means logins are switched off on this server."""
    return _public(account) if account else {"auth": False}


@router.get("/teacher/students")
def students(account: dict | None = auth.Account) -> list[dict]:
    """One row per student with the headline numbers a teacher needs."""
    auth.teacher_only(account)
    rows = []
    for student in crud.list_students():
        summary = progress_summary(student["user_id"])
        profile = crud.get_profile(student["user_id"]) or {}
        scores = [i["avg"] for i in summary["interview_trend"] if i["avg"] is not None]
        rows.append({
            "user_id": student["user_id"], "name": student["name"], "email": student["email"],
            "branch": profile.get("branch"), "target_companies": profile.get("target_companies", []),
            "placement_date": profile.get("placement_date"),
            "ats_score": (summary["latest_ats"] or {}).get("score"),
            "plan_completion": summary["plan_completion"],
            "interviews": len(summary["interviews"]),
            "interview_avg": round(sum(scores) / len(scores), 2) if scores else None,
            "weak_topics": [t.get("topic") for t in summary["weak_topics"][:3]],
        })
    return rows
