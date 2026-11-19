"""Checks from the security audit (docs/SECURITY_AUDIT.md): spoofed IPs, lookalike emails, ReDoS, smuggling."""

import time

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.api import auth
from app.api.client import client_ip
from app.api.main import app
from app.api.ratelimit import RateLimiter
from app.api.routes import auth as auth_routes
from app.core.config import get_settings
from app.core.guard import find_pii
from app.tools import rag_tools


def make_request(peer: str = "10.0.0.9", **headers: str) -> Request:
    raw = [(k.lower().replace("_", "-").encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "headers": raw, "client": (peer, 1234), "method": "GET", "path": "/"})


@pytest.fixture
def proxy(monkeypatch):
    settings = get_settings()
    def setup(hops: int = 0, secret: str | None = None, header: str = ""):
        monkeypatch.setattr(settings, "trusted_proxy_hops", hops)
        monkeypatch.setattr(settings, "proxy_secret", secret)
        monkeypatch.setattr(settings, "client_ip_header", header)
    return setup


def test_no_proxy_ignores_forwarded_header(proxy):
    proxy(hops=0)
    assert client_ip(make_request(x_forwarded_for="1.2.3.4")) == "10.0.0.9"


def test_one_hop_uses_entry_our_proxy_added_not_the_visitors(proxy):
    proxy(hops=1)
    # The visitor wrote "6.6.6.6"; the host's proxy appended the real address.
    assert client_ip(make_request(x_forwarded_for="6.6.6.6, 203.0.113.7")) == "203.0.113.7"


def test_worker_secret_unlocks_first_entry(proxy):
    proxy(hops=1, secret="s3cret-value")
    req = make_request(x_forwarded_for="198.51.100.4, 172.70.1.1", x_pp_proxy="s3cret-value")
    assert client_ip(req) == "198.51.100.4"


def test_wrong_worker_secret_is_not_trusted(proxy):
    proxy(hops=1, secret="s3cret-value")
    req = make_request(x_forwarded_for="6.6.6.6, 203.0.113.7", x_pp_proxy="guess")
    assert client_ip(req) == "203.0.113.7"


def test_tunnel_header_names_the_visitor(proxy):
    proxy(header="cf-connecting-ip")
    req = make_request(peer="172.18.0.3", cf_connecting_ip="203.0.113.7", x_forwarded_for="6.6.6.6")
    assert client_ip(req) == "203.0.113.7"


def test_tunnel_header_missing_or_garbage_falls_back_to_peer(proxy):
    proxy(header="cf-connecting-ip")
    assert client_ip(make_request(peer="172.18.0.3")) == "172.18.0.3"
    assert client_ip(make_request(peer="172.18.0.3", cf_connecting_ip="nope")) == "172.18.0.3"


def test_garbage_forwarded_value_falls_back_to_peer(proxy):
    proxy(hops=1)
    assert client_ip(make_request(x_forwarded_for="not-an-ip")) == "10.0.0.9"


def test_spoofed_ips_cannot_dodge_login_limit(monkeypatch, tmp_path, proxy):
    proxy(hops=1)
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/sec.db")
    monkeypatch.setattr(auth, "auth_enabled", lambda: True)
    monkeypatch.setattr(auth_routes, "login_limiter", RateLimiter(limit=3, window_s=60))
    c = TestClient(app)
    codes = [c.post("/auth/login", json={"email": f"u{i}@x.com", "password": "wrong-pass"},
                    headers={"X-Forwarded-For": f"9.9.9.{i}, 203.0.113.7"}).status_code for i in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]


@pytest.mark.parametrize("email", ["аsha@college.edu",   # Cyrillic а
                                   "asha@cоllege.edu",   # Cyrillic о
                                   "as ha@college.edu", "asha@college"])
def test_lookalike_or_malformed_emails_rejected(email):
    assert not auth.EMAIL.match(auth.normalise_email(email))


def test_fullwidth_email_folds_to_ascii():
    assert auth.normalise_email("  ＡＳＨＡ@College.EDU ") == "asha@college.edu"
    assert auth.EMAIL.match(auth.normalise_email("ＡＳＨＡ@College.EDU"))


@pytest.mark.parametrize("text", ["a" * 60000, "x@" + "a" * 60000, "a@" * 30000, "1 " * 30000])
def test_pii_scan_is_linear_time(text):
    start = time.perf_counter()
    find_pii(text)
    assert time.perf_counter() - start < 0.5


def test_topic_marker_is_linear_time():
    start = time.perf_counter()
    rag_tools.TOPIC_MARKER.findall("(topic: " * 20000)
    assert time.perf_counter() - start < 0.5


def test_pii_still_found():
    found = find_pii("Mail asha.k+cv@college.edu or call +91 98765 43210.")
    assert found["email"] == ["asha.k+cv@college.edu"] and found["phone"]


def test_request_with_both_length_headers_refused():
    c = TestClient(app)
    r = c.post("/health", content=b"0\r\n\r\n", headers={"Content-Length": "5", "Transfer-Encoding": "chunked"})
    assert r.status_code == 400
