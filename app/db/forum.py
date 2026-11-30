"""Forum posts and replies: create, list (newest first, pinned on top), soft delete, pin."""

from sqlalchemy import or_, select

from app.db.base import session_scope
from app.db.models import ForumPostRow

PAGE_SIZE = 20


def _row(p: ForumPostRow) -> dict:
    return {"id": p.id, "parent_id": p.parent_id, "user_id": p.user_id, "author": p.author_name, "role": p.role,
            "body": p.body, "pinned": p.pinned, "created_at": p.created_at.isoformat()}


def add_post(user_id: str, author: str, role: str, body: str, parent_id: int | None = None,
             db_url: str | None = None) -> dict:
    """Store a post or a reply. A reply to a reply is attached to the top post (one level deep)."""
    with session_scope(db_url) as s:
        if parent_id is not None:
            parent = s.get(ForumPostRow, parent_id)
            if parent is None or parent.deleted:
                raise LookupError("That post no longer exists.")
            parent_id = parent.parent_id or parent.id
        row = ForumPostRow(user_id=user_id, author_name=author, role=role, body=body, parent_id=parent_id)
        s.add(row)
        s.flush()
        return _row(row)


def list_posts(before: int | None = None, db_url: str | None = None) -> dict:
    """A page of top-level posts with their replies. Pinned posts come first on the first page only."""
    with session_scope(db_url) as s:
        top = select(ForumPostRow).where(ForumPostRow.parent_id.is_(None), ForumPostRow.deleted.is_(False))
        pinned = [] if before else list(s.scalars(top.where(ForumPostRow.pinned.is_(True)).order_by(ForumPostRow.id.desc())))
        recent = top.where(ForumPostRow.pinned.is_(False))
        if before:
            recent = recent.where(ForumPostRow.id < before)
        rows = list(s.scalars(recent.order_by(ForumPostRow.id.desc()).limit(PAGE_SIZE + 1)))
        more, rows = len(rows) > PAGE_SIZE, rows[:PAGE_SIZE]
        posts = pinned + rows
        ids = [p.id for p in posts]
        replies = s.scalars(select(ForumPostRow).where(ForumPostRow.parent_id.in_(ids), ForumPostRow.deleted.is_(False))
                            .order_by(ForumPostRow.id)) if ids else []
        by_parent: dict[int, list[dict]] = {}
        for r in replies:
            by_parent.setdefault(r.parent_id, []).append(_row(r))
        return {"posts": [{**_row(p), "replies": by_parent.get(p.id, [])} for p in posts],
                "next_before": rows[-1].id if more else None}


def get_post(post_id: int, db_url: str | None = None) -> dict | None:
    with session_scope(db_url) as s:
        p = s.get(ForumPostRow, post_id)
        return None if p is None or p.deleted else _row(p)


def delete_post(post_id: int, db_url: str | None = None) -> None:
    """Hide a post and its replies."""
    with session_scope(db_url) as s:
        for p in s.scalars(select(ForumPostRow).where(or_(ForumPostRow.id == post_id, ForumPostRow.parent_id == post_id))):
            p.deleted = True


def set_pinned(post_id: int, pinned: bool, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        p = s.get(ForumPostRow, post_id)
        if p is None or p.deleted or p.parent_id is not None:
            raise LookupError("Only a top-level post can be pinned.")
        p.pinned = pinned
