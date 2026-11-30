"""Forum: students and teachers share updates and reply. Teachers can pin announcements and remove any post."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api import auth
from app.api.ratelimit import RateLimiter
from app.core.guard import mask_pii
from app.db import crud, forum

router = APIRouter(tags=["forum"])
# Posting is free (no LLM), but limits keep one account from flooding the page.
forum_limiter = RateLimiter(limit=5, window_s=60)
forum_daily_limiter = RateLimiter(limit=60, window_s=24 * 3600)


class NewPost(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    body: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = None


class Pin(BaseModel):
    pinned: bool = True


def _author(account: dict | None, user_id: str) -> tuple[str, str]:
    """(display name, role). Without logins the profile name is used."""
    if account is not None:
        return account["name"], account["role"]
    profile = crud.get_profile(user_id) or {}
    return profile.get("name") or "Student", "student"


def _may_moderate(account: dict | None) -> bool:
    return account is None or account["role"] == "teacher"


@router.get("/forum/posts")
def list_posts(before: int | None = None, account: dict | None = auth.Account) -> dict:
    """Newest posts first (pinned on top), 20 per page; pass `next_before` to load older ones."""
    page = forum.list_posts(before)
    me = account["user_id"] if account else None
    for post in page["posts"]:
        for item in [post, *post["replies"]]:
            item["mine"] = item.pop("user_id") == me
    page["can_moderate"] = _may_moderate(account)
    return page


@router.post("/forum/posts", status_code=201)
def create_post(req: NewPost, account: dict | None = auth.Account) -> dict:
    auth.own(account, req.user_id)
    body = req.body.strip()
    if not body:
        raise HTTPException(422, "Write something first.")
    forum_limiter.check(req.user_id)
    forum_daily_limiter.check(req.user_id)
    name, role = _author(account, req.user_id)
    try:
        # Phone numbers and emails are hidden: the forum is visible to every signed-in user.
        post = forum.add_post(req.user_id, name, role, mask_pii(body), req.parent_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    post["mine"] = True
    post.pop("user_id")
    return post


@router.delete("/forum/posts/{post_id}", status_code=204)
def delete_post(post_id: int, account: dict | None = auth.Account) -> None:
    """The author or a teacher can remove a post (its replies go with it)."""
    post = forum.get_post(post_id)
    if post is None:
        raise HTTPException(404, "That post no longer exists.")
    if not _may_moderate(account) and post["user_id"] != account["user_id"]:
        raise HTTPException(403, "You can only remove your own posts.")
    forum.delete_post(post_id)


@router.post("/forum/posts/{post_id}/pin")
def pin_post(post_id: int, req: Pin, account: dict | None = auth.Account) -> dict:
    """Teachers pin announcements to the top of the forum."""
    auth.teacher_only(account)
    try:
        forum.set_pinned(post_id, req.pinned)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"id": post_id, "pinned": req.pinned}
