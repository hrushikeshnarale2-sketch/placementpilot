"""Sign-up email checks: the DNS domain check and the 6-digit verification code."""

from datetime import UTC, datetime, timedelta

import dns.resolver
import pytest
from fastapi.testclient import TestClient

from app.api import auth, email_check, mailer
from app.api.main import app
from app.api.ratelimit import RateLimiter
from app.api.routes import auth as auth_routes
from app.core.config import get_settings
from app.db import crud
from app.db.base import session_scope
from app.db.models import EmailVerificationRow


@pytest.fixture
def site(monkeypatch, tmp_path):
    """Logins on, SMTP 'configured', and every mailed code captured in `sent` instead of sent."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/verify.db")
    for key, value in {"smtp_host": "smtp.test", "smtp_user": "bot@test.dev", "smtp_password": "pw"}.items():
        monkeypatch.setattr(settings, key, value)
    monkeypatch.setattr(auth, "auth_enabled", lambda: True)
    monkeypatch.setattr(auth_routes, "login_limiter", RateLimiter(limit=1000))
    monkeypatch.setattr(auth_routes, "code_limiter", RateLimiter(limit=1000))
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_routes, "send_code", lambda to, code, minutes: sent.append((to, code)))
    return TestClient(app), sent


def signup(c, email="asha@college.edu"):
    return c.post("/auth/signup", json={"name": "Asha", "email": email, "password": "correct-horse"})


def test_signup_mails_a_code_and_blocks_until_verified(site):
    c, sent = site
    body = signup(c).json()
    assert body["verified"] is False and body["code_sent"] is True
    assert sent[0][0] == "asha@college.edu" and len(sent[0][1]) == 6
    blocked = c.get(f"/profile/{body['user_id']}")
    assert blocked.status_code == 403 and blocked.headers["X-PP-Verify"] == "required"
    assert c.get("/auth/me").json()["verified"] is False  # /auth/me still answers, so the page can ask for the code


def test_right_code_verifies(site):
    c, sent = site
    user_id = signup(c).json()["user_id"]
    assert c.post("/auth/verify", json={"code": sent[-1][1]}).json()["verified"] is True
    assert c.get(f"/profile/{user_id}").status_code == 404  # past the gate: just no profile yet
    assert c.post("/auth/verify", json={"code": sent[-1][1]}).json()["verified"] is True  # repeat is harmless


def test_wrong_codes_lock_after_five(site):
    c, sent = site
    signup(c)
    real = sent[-1][1]
    wrong = "000000" if real != "000000" else "111111"
    details = [c.post("/auth/verify", json={"code": wrong}).json()["detail"] for _ in range(5)]
    assert "not right" in details[0] and "Too many" in details[-1]
    assert "Too many" in c.post("/auth/verify", json={"code": real}).json()["detail"]  # even the right one now


def test_expired_code_refused(site):
    c, sent = site
    signup(c)
    with session_scope() as s:
        row = s.query(EmailVerificationRow).one()
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    assert "expired" in c.post("/auth/verify", json={"code": sent[-1][1]}).json()["detail"]


def test_resend_waits_a_minute_then_replaces_code(site):
    c, sent = site
    signup(c)
    assert c.post("/auth/verify/resend").status_code == 429
    with session_scope() as s:
        s.query(EmailVerificationRow).one().sent_at = datetime.now(UTC) - timedelta(minutes=2)
    assert c.post("/auth/verify/resend").json()["code_sent"] is True
    old, new = sent[0][1], sent[1][1]
    if old != new:
        assert c.post("/auth/verify", json={"code": old}).status_code == 400
    assert c.post("/auth/verify", json={"code": new}).json()["verified"] is True


@pytest.mark.parametrize("code", ["12345", "abcdef", "1234567"])
def test_code_must_be_six_digits(site, code):
    c, _ = site
    signup(c)
    assert c.post("/auth/verify", json={"code": code}).status_code == 422


def test_no_smtp_means_no_verification_step(site, monkeypatch):
    c, sent = site
    monkeypatch.setattr(get_settings(), "smtp_host", None)
    body = signup(c).json()
    assert body["verified"] is True and not sent


def test_codes_are_hashed_in_database(site):
    c, sent = site
    signup(c)
    with session_scope() as s:
        assert sent[-1][1] not in s.query(EmailVerificationRow).one().code_hash


def test_dead_domain_refused_at_signup(site, monkeypatch):
    c, _ = site
    monkeypatch.setattr(get_settings(), "email_check_domain", True)
    monkeypatch.setattr(auth_routes, "domain_accepts_mail", lambda d: d != "colege.edu")
    r = signup(c, "asha@colege.edu")
    assert r.status_code == 400 and "colege.edu" in r.json()["detail"]
    assert signup(c, "asha@college.edu").status_code == 200


def test_unknown_dns_result_does_not_block(site, monkeypatch):
    c, _ = site
    monkeypatch.setattr(get_settings(), "email_check_domain", True)
    monkeypatch.setattr(auth_routes, "domain_accepts_mail", lambda d: None)
    assert signup(c).status_code == 200


# ---------- domain_accepts_mail with a fake resolver ----------

class FakeMX:
    def __init__(self, exchange):
        self.exchange = exchange


@pytest.fixture
def resolver(monkeypatch):
    email_check.domain_accepts_mail.cache_clear()
    table: dict = {}

    def resolve(domain, kind, lifetime):
        result = table.get((domain, kind), dns.resolver.NoAnswer())
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(email_check.dns.resolver, "resolve", resolve)
    yield table
    email_check.domain_accepts_mail.cache_clear()


def test_mx_record_means_yes(resolver):
    resolver[("gmail.com", "MX")] = [FakeMX("gmail-smtp-in.l.google.com.")]
    assert email_check.domain_accepts_mail("gmail.com") is True


def test_nonexistent_domain_means_no(resolver):
    resolver[("colege.edu", "MX")] = dns.resolver.NXDOMAIN()
    assert email_check.domain_accepts_mail("colege.edu") is False


def test_null_mx_means_no(resolver):
    resolver[("nomail.test", "MX")] = [FakeMX(".")]
    assert email_check.domain_accepts_mail("nomail.test") is False


def test_no_mx_falls_back_to_address(resolver):
    resolver[("tiny.dev", "A")] = ["203.0.113.5"]
    assert email_check.domain_accepts_mail("tiny.dev") is True


def test_dns_timeout_is_unknown(resolver):
    resolver[("slow.dev", "MX")] = dns.resolver.LifetimeTimeout(timeout=3.0, errors={})
    assert email_check.domain_accepts_mail("slow.dev") is None


# ---------- mailer ----------

def test_message_has_code_in_subject_and_body(monkeypatch):
    monkeypatch.setattr(get_settings(), "smtp_user", "bot@test.dev")
    msg = mailer.code_message("asha@college.edu", "482913", 10)
    assert msg["Subject"].startswith("482913") and "482913" in msg.get_content() and msg["From"] == "bot@test.dev"


def test_send_without_smtp_returns_reason():
    assert "not set up" in mailer.send_code("a@b.co", "123456", 10)


def test_smtp_failure_is_reported_not_raised(monkeypatch):
    settings = get_settings()
    for key, value in {"smtp_host": "smtp.test", "smtp_user": "u", "smtp_password": "p"}.items():
        monkeypatch.setattr(settings, key, value)

    def refuse(*a, **k):
        raise ConnectionRefusedError
    monkeypatch.setattr(mailer.smtplib, "SMTP", refuse)
    assert "could not send" in mailer.send_code("a@b.co", "123456", 10)


def test_code_generator_uses_six_digits():
    codes = {auth.new_code() for _ in range(200)}
    assert all(len(c) == 6 and c.isdigit() for c in codes) and len(codes) > 150


def test_crud_none_when_no_code(tmp_path):
    url = f"sqlite:///{tmp_path}/x.db"
    acct = crud.create_account("z@z.co", "Z", "h", "student", "z-1", db_url=url)
    assert crud.check_email_code(acct["id"], "x", 5, db_url=url) == "none"


def test_login_when_unverified_sends_code_only_if_old_one_expired(site):
    c, sent = site
    signup(c)
    c.post("/auth/logout")

    def login():
        return c.post("/auth/login", json={"email": "asha@college.edu", "password": "correct-horse"}).json()
    assert login()["verified"] is False and len(sent) == 1  # signup code still fresh: no new mail
    with session_scope() as s:
        s.query(EmailVerificationRow).one().sent_at = datetime.now(UTC) - timedelta(minutes=11)
    assert login()["code_sent"] is True and len(sent) == 2


def test_brevo_api_used_when_key_set(monkeypatch):
    import httpx
    import respx

    settings = get_settings()
    monkeypatch.setattr(settings, "brevo_api_key", "k")
    monkeypatch.setattr(settings, "mail_from", "PlacementPilot <bot@test.dev>")
    with respx.mock:
        route = respx.post(mailer.BREVO_URL).mock(return_value=httpx.Response(201, json={"messageId": "1"}))
        assert mailer.send_code("asha@college.edu", "482913", 10) is None
        import json
        sent = json.loads(route.calls[0].request.content)
        assert route.calls[0].request.headers["api-key"] == "k"
        assert sent["sender"] == {"email": "bot@test.dev", "name": "PlacementPilot"} and "482913" in sent["subject"]


def test_brevo_rejection_is_reported(monkeypatch):
    import httpx
    import respx

    settings = get_settings()
    monkeypatch.setattr(settings, "brevo_api_key", "bad")
    monkeypatch.setattr(settings, "mail_from", "bot@test.dev")
    with respx.mock:
        respx.post(mailer.BREVO_URL).mock(return_value=httpx.Response(401, json={"message": "Key not found"}))
        assert "could not send" in mailer.send_code("asha@college.edu", "482913", 10)
