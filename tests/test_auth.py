"""Logins: sign-up, sign-in, sessions, and who may read or change whose data."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api import auth
from app.api.main import app
from app.api.ratelimit import RateLimiter
from app.api.routes import auth as auth_routes
from app.core.config import get_settings


@pytest.fixture
def site(monkeypatch, tmp_path):
    """The real app with logins on, an empty database and a known teacher code."""
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/auth.db")
    monkeypatch.setattr(settings, "teacher_code", "teach-123")
    monkeypatch.setattr(auth, "auth_enabled", lambda: True)
    monkeypatch.setattr(auth_routes, "login_limiter", RateLimiter(limit=1000))
    return lambda: TestClient(app)  # each client has its own cookie jar, like a separate browser


def signup(c, email="asha@college.edu", role="student", **extra):
    return c.post("/auth/signup", json={"name": "Asha", "email": email, "password": "correct-horse", "role": role, **extra})


def profile(user_id):
    return {"user_id": user_id, "name": "Asha", "branch": "CSE", "grad_year": 2027, "target_companies": ["Acme"],
            "target_roles": ["SDE"], "placement_date": str(date.today() + timedelta(days=20)), "hours_per_day": 3}


def test_password_hash_is_salted_and_verifies():
    a, b = auth.hash_password("correct-horse"), auth.hash_password("correct-horse")
    assert a != b and "correct-horse" not in a
    assert auth.verify_password("correct-horse", a)
    assert not auth.verify_password("wrong", a) and not auth.verify_password("x", "garbage")


def test_signup_signs_in_and_me_reports_the_account(site):
    c = site()
    assert c.get("/auth/me").status_code == 401
    r = signup(c, email="  Asha@College.EDU ")
    assert r.status_code == 200 and r.json()["email"] == "asha@college.edu" and r.json()["role"] == "student"
    assert "password" not in r.text
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert c.get("/auth/me").json()["user_id"] == r.json()["user_id"]


def test_signup_rejects_bad_input_and_duplicates(site):
    c = site()
    assert signup(c, email="not-an-email").status_code == 400
    assert c.post("/auth/signup", json={"name": "A", "email": "a@b.co", "password": "short"}).status_code == 422
    assert signup(c).status_code == 200
    assert signup(site()).status_code == 409


def test_login_logout_and_wrong_password(site):
    signup(site())
    c = site()
    wrong = c.post("/auth/login", json={"email": "asha@college.edu", "password": "nope-nope"})
    unknown = c.post("/auth/login", json={"email": "ghost@college.edu", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()  # no account probing
    assert c.post("/auth/login", json={"email": "ASHA@college.edu", "password": "correct-horse"}).status_code == 200
    assert c.get("/auth/me").status_code == 200
    assert c.post("/auth/logout").status_code == 200
    assert c.get("/auth/me").status_code == 401


def test_login_attempts_are_rate_limited(site, monkeypatch):
    monkeypatch.setattr(auth_routes, "login_limiter", RateLimiter(limit=3))
    c = site()
    codes = [c.post("/auth/login", json={"email": "a@b.co", "password": "guess-guess"}).status_code for _ in range(4)]
    assert codes[-1] == 429


def test_signed_out_requests_are_refused(site):
    c = site()
    assert c.get("/profile/u1").status_code == 401
    assert c.get("/progress/u1").status_code == 401
    assert c.post("/chat", json={"user_id": "u1", "message": "hi"}).status_code == 401
    assert c.get("/teacher/students").status_code == 401
    assert c.get("/health").status_code == 200 and c.get("/companies").status_code == 200


def test_students_only_reach_their_own_data(site):
    asha, ravi = site(), site()
    a = signup(asha).json()["user_id"]
    r = signup(ravi, email="ravi@college.edu").json()["user_id"]
    assert asha.post("/profile", json=profile(a)).status_code == 200
    assert ravi.get(f"/profile/{a}").status_code == 403
    assert ravi.get(f"/progress/{a}").status_code == 403
    assert ravi.get(f"/plan/{a}").status_code == 403
    assert ravi.post("/profile", json=profile(a)).status_code == 403
    assert ravi.post("/chat", json={"user_id": a, "message": "hi"}).status_code == 403
    assert ravi.post("/upload/resume", data={"user_id": a}, files={"file": ("r.pdf", b"%PDF-1.4")}).status_code == 403
    # a student cannot join another student's conversation thread either
    assert ravi.post("/chat", json={"user_id": r, "message": "hi", "thread_id": a}).status_code == 403
    assert ravi.get("/teacher/students").status_code == 403


def test_teacher_needs_the_code_and_gets_read_only_access(site):
    student, teacher = site(), site()
    sid = signup(student).json()["user_id"]
    student.post("/profile", json=profile(sid))
    assert signup(teacher, email="rao@college.edu", role="teacher").status_code == 403
    assert signup(teacher, email="rao@college.edu", role="teacher", teacher_code="wrong").status_code == 403
    assert signup(teacher, email="rao@college.edu", role="teacher", teacher_code="teach-123").json()["role"] == "teacher"

    rows = teacher.get("/teacher/students").json()
    assert [(s["user_id"], s["branch"], s["target_companies"]) for s in rows] == [(sid, "CSE", ["Acme"])]
    assert "password_hash" not in rows[0]
    assert teacher.get(f"/progress/{sid}").status_code == 200
    assert teacher.get(f"/profile/{sid}").status_code == 200
    assert teacher.post("/profile", json=profile(sid)).status_code == 403
    assert teacher.patch(f"/plan/{sid}/tasks/0", json={"done": True}).status_code == 403


def test_teacher_signup_is_off_without_a_code(site, monkeypatch):
    monkeypatch.setattr(get_settings(), "teacher_code", None)
    assert signup(site(), role="teacher", teacher_code="anything").status_code == 403


def test_logins_can_be_switched_off(site, monkeypatch):
    monkeypatch.setattr(auth, "auth_enabled", lambda: False)
    c = site()
    assert c.get("/auth/me").json() == {"auth": False}
    assert c.get("/profile/nobody").status_code == 404


def test_change_password_keeps_this_device_and_signs_out_others(site):
    laptop = site()
    signup(laptop)
    phone = site()
    phone.post("/auth/login", json={"email": "asha@college.edu", "password": "correct-horse"})
    bad = laptop.post("/auth/password", json={"current_password": "wrong-one", "new_password": "new-horse-1"})
    same = laptop.post("/auth/password", json={"current_password": "correct-horse", "new_password": "correct-horse"})
    assert bad.status_code == 403 and same.status_code == 400
    ok = laptop.post("/auth/password", json={"current_password": "correct-horse", "new_password": "new-horse-1"})
    assert ok.status_code == 200 and ok.json()["other_sessions_signed_out"] == 1
    assert laptop.get("/auth/me").status_code == 200       # this device stays signed in
    assert phone.get("/auth/me").status_code == 401        # the other one is signed out
    fresh = site()
    assert fresh.post("/auth/login", json={"email": "asha@college.edu", "password": "correct-horse"}).status_code == 401
    assert fresh.post("/auth/login", json={"email": "asha@college.edu", "password": "new-horse-1"}).status_code == 200


def test_sign_out_everywhere(site):
    a, b = site(), site()
    signup(a)
    b.post("/auth/login", json={"email": "asha@college.edu", "password": "correct-horse"})
    assert a.post("/auth/logout-all").status_code == 200
    assert a.get("/auth/me").status_code == 401 and b.get("/auth/me").status_code == 401


def test_frontend_files_are_revalidated():
    """Pages and scripts carry no-cache, so an update never mixes new HTML with cached old JS."""
    from fastapi.testclient import TestClient

    from app.api.main import app

    res = TestClient(app).get("/login.js")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-cache"
