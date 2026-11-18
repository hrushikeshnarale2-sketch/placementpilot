"""Sign up, sign in, sign out, and the teacher's list of students."""

import hmac
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.api import auth
from app.api.client import client_ip
from app.api.email_check import domain_accepts_mail
from app.api.mailer import send_code
from app.api.ratelimit import RateLimiter
from app.core.config import get_settings
from app.db import crud
from app.tools.progress_tools import progress_summary

router = APIRouter(tags=["accounts"])
login_limiter = RateLimiter(limit=8, window_s=60)  # slows down password guessing
code_limiter = RateLimiter(limit=5, window_s=3600)  # new codes per account per hour: 5 codes x 5 guesses max


class SignUp(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=254)
    password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)
    role: Literal["student", "teacher"] = "student"
    teacher_code: str | None = Field(default=None, max_length=200)


class SignIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class VerifyCode(BaseModel):
    code: str = Field(pattern=r"^\s*\d{6}\s*$")


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


def _public(account: dict, **extra: object) -> dict:
    return {"auth": True, **{k: account[k] for k in ("user_id", "name", "email", "role")},
            "verified": auth.is_verified(account), **extra}


def _send_new_code(account: dict) -> dict:
    """Make, store and email a fresh code. Returns {code_sent, mail_error?} for the response."""
    code = auth.new_code()
    crud.save_email_code(account["id"], auth.code_hash(account["id"], code), auth.CODE_MINUTES)
    error = send_code(account["email"], code, auth.CODE_MINUTES)
    return {"code_sent": error is None, **({"mail_error": error} if error else {})}


def _check_domain(email: str) -> None:
    """Refuse domains that cannot receive mail. Unknown (DNS unreachable) is let through."""
    if not get_settings().email_check_domain:
        return
    domain = email.rsplit("@", 1)[1]
    if domain_accepts_mail(domain) is False:
        raise HTTPException(400, f"No mail server answers for \"{domain}\". Check the spelling of your email.")


@router.post("/auth/signup")
def sign_up(body: SignUp, request: Request, response: Response) -> dict:
    """Create a student account, or a teacher account when the teacher code matches."""
    login_limiter.check("signup:" + client_ip(request))
    email = auth.normalise_email(body.email)
    if not auth.EMAIL.match(email):
        raise HTTPException(400, "Enter a valid email address.")
    _check_domain(email)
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
    extra = _send_new_code(account) if auth.verification_required() else {}
    return _public(account, **extra)


@router.post("/auth/login")
def sign_in(body: SignIn, request: Request, response: Response) -> dict:
    email = auth.normalise_email(body.email)
    login_limiter.check("login:" + email)
    login_limiter.check("login-ip:" + client_ip(request))
    account = crud.account_by_email(email)
    # Same message for "no such email" and "wrong password", so the form cannot be used to list accounts.
    if account is None or not auth.verify_password(body.password, account["password_hash"]):
        raise HTTPException(401, "Email or password is not right.")
    auth.start_session(response, account["id"])
    extra = {}
    if not auth.is_verified(account):  # e.g. signed up before verification existed, or the old code expired
        last = crud.last_code_sent(account["id"])
        if last is None or (datetime.now(UTC) - last).total_seconds() > auth.CODE_MINUTES * 60:
            extra = _send_new_code(account)
    return _public(account, **extra)


@router.post("/auth/verify")
def verify_email(body: VerifyCode, account: dict | None = auth.SignedIn) -> dict:
    """Confirm the email with the 6-digit code that was mailed to it."""
    if account is None or auth.is_verified(account):
        return _public(account) if account else {"auth": False}
    result = crud.check_email_code(account["id"], auth.code_hash(account["id"], body.code.strip()),
                                   auth.MAX_CODE_ATTEMPTS)
    messages = {"wrong": "That code is not right. Check the latest email and try again.",
                "expired": "That code has expired. Send a new one.",
                "locked": "Too many wrong tries. Send a new code.",
                "none": "No code has been sent yet. Send one first."}
    if result != "ok":
        raise HTTPException(400, messages[result])
    return _public(account)


@router.post("/auth/verify/resend")
def resend_code(account: dict | None = auth.SignedIn) -> dict:
    """Email a new code. At most one a minute and five an hour per account."""
    if account is None or auth.is_verified(account):
        return {"code_sent": False, "verified": True}
    last = crud.last_code_sent(account["id"])
    if last is not None:
        wait = auth.RESEND_AFTER_S - (datetime.now(UTC) - last).total_seconds()
        if wait > 0:
            raise HTTPException(429, f"Wait {int(wait) + 1} s before asking for another code.")
    code_limiter.check("code:" + str(account["id"]))
    return _send_new_code(account)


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
def sign_out_everywhere(request: Request, response: Response, account: dict | None = auth.SignedIn) -> dict:
    """Sign out on every device, including this one."""
    if account is None:
        raise HTTPException(400, "Logins are switched off on this server.")
    crud.delete_other_sessions(account["id"], keep_token_hash=None)
    auth.end_session(request, response)
    return {"ok": True}


@router.get("/auth/me")
def me(account: dict | None = auth.SignedIn) -> dict:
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
