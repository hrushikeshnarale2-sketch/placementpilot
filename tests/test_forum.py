"""Forum: posting, replies, who may delete or pin, limits and privacy."""

import pytest

from app.api.ratelimit import RateLimiter
from app.api.routes import forum as forum_routes
from tests.test_auth import signup


@pytest.fixture
def forum_site(site, monkeypatch):
    monkeypatch.setattr(forum_routes, "forum_limiter", RateLimiter(limit=1000))
    monkeypatch.setattr(forum_routes, "forum_daily_limiter", RateLimiter(limit=1000))
    return site


def post(c, uid, body, parent_id=None):
    return c.post("/forum/posts", json={"user_id": uid, "body": body, "parent_id": parent_id})


def test_post_reply_and_list(forum_site):
    asha, ravi = forum_site(), forum_site()
    a = signup(asha).json()["user_id"]
    r = signup(ravi, email="ravi@college.edu").json()["user_id"]
    first = post(asha, a, "TCS NQT results are out!").json()
    reply = post(ravi, r, "Congrats! Call me on 98765 43210", first["id"]).json()
    nested = post(asha, a, "Thanks", reply["id"]).json()
    assert nested["parent_id"] == first["id"]  # replies stay one level deep
    page = asha.get("/forum/posts").json()
    top = page["posts"][0]
    assert top["body"] == "TCS NQT results are out!" and top["author"] == "Asha" and top["mine"]
    assert [x["mine"] for x in top["replies"]] == [False, True]
    assert "98765" not in top["replies"][0]["body"]  # phone numbers are hidden
    assert "user_id" not in top and page["can_moderate"] is False


def test_only_author_or_teacher_can_delete_and_only_teacher_can_pin(forum_site):
    asha, ravi, teacher = forum_site(), forum_site(), forum_site()
    a = signup(asha).json()["user_id"]
    r = signup(ravi, email="ravi@college.edu").json()["user_id"]
    signup(teacher, email="rao@college.edu", role="teacher", teacher_code="teach-123")
    p1 = post(asha, a, "Mine").json()["id"]
    p2 = post(ravi, r, "Ravi's").json()["id"]
    assert ravi.delete(f"/forum/posts/{p1}").status_code == 403
    assert asha.delete(f"/forum/posts/{p1}").status_code == 204
    assert asha.post(f"/forum/posts/{p2}/pin", json={"pinned": True}).status_code == 403
    assert teacher.post(f"/forum/posts/{p2}/pin", json={"pinned": True}).status_code == 200
    assert teacher.delete(f"/forum/posts/{p2}").status_code == 204
    assert asha.get("/forum/posts").json()["posts"] == []


def test_pinned_first_and_paging(forum_site, monkeypatch):
    monkeypatch.setattr("app.db.forum.PAGE_SIZE", 2)
    asha, teacher = forum_site(), forum_site()
    a = signup(asha).json()["user_id"]
    signup(teacher, email="rao@college.edu", role="teacher", teacher_code="teach-123")
    ids = [post(asha, a, f"post {i}").json()["id"] for i in range(4)]
    teacher.post(f"/forum/posts/{ids[0]}/pin", json={"pinned": True})
    page = asha.get("/forum/posts").json()
    assert [p["body"] for p in page["posts"]] == ["post 0", "post 3", "post 2"]
    older = asha.get(f"/forum/posts?before={page['next_before']}").json()
    assert [p["body"] for p in older["posts"]] == ["post 1"] and older["next_before"] is None


def test_cannot_post_as_someone_else_or_empty(forum_site):
    asha, ravi = forum_site(), forum_site()
    signup(asha)
    r = signup(ravi, email="ravi@college.edu").json()["user_id"]
    assert post(asha, r, "pretending").status_code == 403
    assert post(ravi, r, "   ").status_code == 422
    assert forum_site().get("/forum/posts").status_code == 401  # signed out


def test_posting_is_rate_limited(site, monkeypatch):
    monkeypatch.setattr(forum_routes, "forum_limiter", RateLimiter(limit=2))
    c = site()
    uid = signup(c).json()["user_id"]
    assert [post(c, uid, "hi").status_code for _ in range(3)] == [201, 201, 429]
