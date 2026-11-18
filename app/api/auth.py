"""Logins: password hashing, session cookies and the checks that tie every request to its account.

Passwords are hashed with scrypt (standard library, deliberately slow and salted). The browser holds a
random session token in an HttpOnly cookie; the database stores only its hash.
"""

import hashlib
import hmac
import re
import secrets
import unicodedata

from fastapi import Depends, HTTPException, Request, Response

from app.core.config import get_settings
from app.db import crud

COOKIE = "pp_session"
# ASCII only: a Cyrillic "а" looks exactly like a Latin "a", so Unicode would let someone register a lookalike
# of another student's email. Each part is a plain character class, so matching takes linear time.
EMAIL = re.compile(r"^[a-z0-9._%+-]{1,64}@[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})*\.[a-z]{2,24}$")
MIN_PASSWORD = 8
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}


def auth_enabled() -> bool:
    """Logins are on unless AUTH_REQUIRED=false (tests and quick local experiments)."""
    return get_settings().auth_required


def normalise_email(raw: str) -> str:
    """NFKC-fold lookalike forms (full-width letters, ligatures), trim whitespace and lower-case."""
    return unicodedata.normalize("NFKC", raw or "").strip().lower()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest)  # constant-time, so timing reveals nothing


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_user_id(email: str) -> str:
    """A readable, unique id for the account's data, e.g. `asha-3f9a1c`."""
    stem = re.sub(r"[^a-z0-9]+", "-", email.split("@")[0].lower()).strip("-")[:24] or "user"
    return f"{stem}-{secrets.token_hex(3)}"


def start_session(response: Response, account_id: int) -> None:
    """Create a session and hand its token to the browser as an HttpOnly cookie."""
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    crud.add_session(_token_hash(token), account_id, settings.session_days)
    response.set_cookie(COOKIE, token, max_age=settings.session_days * 86400, httponly=True, samesite="lax",
                        secure=settings.cookie_secure, path="/")


def session_hash(request: Request) -> str | None:
    """Hash of this browser's session token (what the database stores), or None if there is none."""
    token = request.cookies.get(COOKIE)
    return _token_hash(token) if token else None


def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        crud.delete_session(_token_hash(token))
    response.delete_cookie(COOKIE, path="/")


def signed_in_account(request: Request) -> dict | None:
    """Dependency: the signed-in account, verified email or not. None when logins are off; 401 if signed out."""
    if not auth_enabled():
        return None
    token = request.cookies.get(COOKIE)
    account = crud.account_for_session(_token_hash(token)) if token else None
    if account is None:
        raise HTTPException(401, "Please sign in.")
    return account


def current_account(request: Request) -> dict | None:
    """Dependency for everything else: signed in *and* (when verification is on) the email is confirmed."""
    account = signed_in_account(request)
    if account is not None and not is_verified(account):
        # The header lets the browser send the student to the code screen without reading the body.
        raise HTTPException(403, "Please verify your email first.", headers={"X-PP-Verify": "required"})
    return account


Account = Depends(current_account)
SignedIn = Depends(signed_in_account)


# ---------- email verification ----------

CODE_MINUTES = 10
MAX_CODE_ATTEMPTS = 5
RESEND_AFTER_S = 60


def verification_required() -> bool:
    """On when EMAIL_VERIFICATION is true and an SMTP server is configured (otherwise no code could arrive)."""
    from app.api.mailer import mail_configured

    return get_settings().email_verification and mail_configured()


def is_verified(account: dict) -> bool:
    return not verification_required() or crud.email_verified(account["id"])


def new_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"  # secrets, not random: the code must not be predictable


def code_hash(account_id: int, code: str) -> str:
    return hashlib.sha256(f"{account_id}:{code}".encode()).hexdigest()


def own(account: dict | None, user_id: str, *, read: bool = False) -> None:
    """Allow the request only for the account's own data. Teachers may also read (never change) a student's."""
    if account is None or account["user_id"] == user_id:
        return
    if read and account["role"] == "teacher":
        return
    raise HTTPException(403, "You can only open your own data.")


def teacher_only(account: dict | None) -> None:
    if account is not None and account["role"] != "teacher":
        raise HTTPException(403, "This page is for teachers.")
