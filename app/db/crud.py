"""CRUD helpers. Every function takes an optional `db_url` so tests can use a temp database."""

import hmac
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.guard import mask_pii
from app.core.schemas import Profile
from app.db.base import session_scope
from app.db.models import (
    AccountRow,
    EmailVerificationRow,
    GuardEventRow,
    InterviewAnswerRow,
    InterviewSessionRow,
    PlanRow,
    ProfileRow,
    ReportRow,
    ResumeRow,
    SessionRow,
    User,
)

REPORT_KINDS = ("ats", "github", "coding")


def ensure_user(user_id: str, name: str = "", db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        user = s.get(User, user_id)
        if user is None:
            s.add(User(id=user_id, name=name))
        elif name and user.name != name:
            user.name = name


def upsert_profile(profile: Profile, db_url: str | None = None) -> dict:
    ensure_user(profile.user_id, profile.name, db_url)
    data = profile.model_dump(mode="json")
    with session_scope(db_url) as s:
        row = s.get(ProfileRow, profile.user_id)
        if row is None:
            s.add(ProfileRow(user_id=profile.user_id, json=data))
        else:
            row.json = data
    return data


def get_profile(user_id: str, db_url: str | None = None) -> dict | None:
    with session_scope(db_url) as s:
        row = s.get(ProfileRow, user_id)
        return dict(row.json) if row else None


def add_resume(user_id: str, file_path: str, parsed: dict | None = None, db_url: str | None = None) -> int:
    ensure_user(user_id, db_url=db_url)
    with session_scope(db_url) as s:
        row = ResumeRow(user_id=user_id, file_path=file_path, parsed_json=parsed)
        s.add(row)
        s.flush()
        return row.id


def latest_resume(user_id: str, db_url: str | None = None) -> dict | None:
    with session_scope(db_url) as s:
        row = s.scalars(select(ResumeRow).where(ResumeRow.user_id == user_id)
                        .order_by(ResumeRow.uploaded_at.desc(), ResumeRow.id.desc())).first()
        return {"id": row.id, "file_path": row.file_path, "parsed": row.parsed_json} if row else None


def add_report(user_id: str, kind: str, data: dict, db_url: str | None = None) -> int:
    if kind not in REPORT_KINDS:
        raise ValueError(f"kind must be one of {REPORT_KINDS}")
    ensure_user(user_id, db_url=db_url)
    with session_scope(db_url) as s:
        row = ReportRow(user_id=user_id, kind=kind, json=data)
        s.add(row)
        s.flush()
        return row.id


def list_reports(user_id: str, kind: str | None = None, db_url: str | None = None) -> list[dict]:
    """Reports oldest first (so the dashboard can draw a history line)."""
    with session_scope(db_url) as s:
        q = select(ReportRow).where(ReportRow.user_id == user_id)
        if kind:
            q = q.where(ReportRow.kind == kind)
        rows = s.scalars(q.order_by(ReportRow.created_at, ReportRow.id)).all()
        return [{"id": r.id, "kind": r.kind, "data": r.json, "created_at": r.created_at.isoformat()} for r in rows]


def latest_reports(user_id: str, db_url: str | None = None) -> dict[str, dict]:
    """Newest report of each kind, keyed like the graph state ("ats_report", ...). Missing kinds are left out."""
    latest: dict[str, dict] = {}
    for r in list_reports(user_id, db_url=db_url):  # oldest first, so later rows win
        latest[f"{r['kind']}_report"] = r["data"]
    return latest


def save_plan(user_id: str, plan: list[dict], approved: bool = False, db_url: str | None = None) -> int:
    ensure_user(user_id, db_url=db_url)
    with session_scope(db_url) as s:
        row = PlanRow(user_id=user_id, json=plan, approved=approved)
        s.add(row)
        s.flush()
        return row.id


def set_plan_approved(plan_id: int, approved: bool = True, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        row = s.get(PlanRow, plan_id)
        if row is None:
            raise ValueError(f"No plan with id {plan_id}")
        row.approved = approved


def update_plan_tasks(plan_id: int, plan: list[dict], db_url: str | None = None) -> None:
    """Replace a plan's tasks (e.g. after the student ticks tasks as done)."""
    with session_scope(db_url) as s:
        row = s.get(PlanRow, plan_id)
        if row is None:
            raise ValueError(f"No plan with id {plan_id}")
        row.json = plan


def latest_plan(user_id: str, approved_only: bool = False, db_url: str | None = None) -> dict | None:
    with session_scope(db_url) as s:
        q = select(PlanRow).where(PlanRow.user_id == user_id)
        if approved_only:
            q = q.where(PlanRow.approved.is_(True))
        row = s.scalars(q.order_by(PlanRow.created_at.desc(), PlanRow.id.desc())).first()
        return {"id": row.id, "plan": row.json, "approved": row.approved,
                "created_at": row.created_at.isoformat()} if row else None


def start_interview(user_id: str, company: str, round: str, mode: str, db_url: str | None = None) -> int:
    ensure_user(user_id, db_url=db_url)
    with session_scope(db_url) as s:
        row = InterviewSessionRow(user_id=user_id, company=company, round=round, mode=mode)
        s.add(row)
        s.flush()
        return row.id


def add_answer(session_id: int, question: str, answer: str, grade: dict, db_url: str | None = None) -> int:
    with session_scope(db_url) as s:
        row = InterviewAnswerRow(session_id=session_id, question=question, answer=answer, grade_json=grade)
        s.add(row)
        s.flush()
        return row.id


def finish_interview(session_id: int, summary: dict, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        row = s.get(InterviewSessionRow, session_id)
        if row is None:
            raise ValueError(f"No interview session with id {session_id}")
        row.summary_json, row.ended_at = summary, datetime.now(UTC)


def list_interviews(user_id: str, db_url: str | None = None) -> list[dict]:
    """Interview sessions oldest first, each with its graded answers."""
    with session_scope(db_url) as s:
        sessions = s.scalars(select(InterviewSessionRow).where(InterviewSessionRow.user_id == user_id)
                             .order_by(InterviewSessionRow.started_at, InterviewSessionRow.id)).all()
        out = []
        for sess in sessions:
            answers = s.scalars(select(InterviewAnswerRow).where(InterviewAnswerRow.session_id == sess.id)
                                .order_by(InterviewAnswerRow.id)).all()
            out.append({"id": sess.id, "company": sess.company, "round": sess.round, "mode": sess.mode,
                        "started_at": sess.started_at.isoformat(),
                        "ended_at": sess.ended_at.isoformat() if sess.ended_at else None,
                        "summary": sess.summary_json,
                        "answers": [{"question": a.question, "answer": a.answer, "grade": a.grade_json} for a in answers]})
        return out


def add_guard_event(user_id: str, kind: str, detail: str = "", db_url: str | None = None) -> None:
    """Record a guardrail trigger. Only a short excerpt is kept, never the whole message."""
    with session_scope(db_url) as s:
        s.add(GuardEventRow(user_id=user_id, kind=kind, detail=mask_pii(detail)[:200]))


def guard_counts(user_id: str, db_url: str | None = None) -> dict[str, int]:
    """How often each guardrail fired for this user."""
    with session_scope(db_url) as s:
        rows = s.scalars(select(GuardEventRow.kind).where(GuardEventRow.user_id == user_id)).all()
    counts: dict[str, int] = {}
    for kind in rows:
        counts[kind] = counts.get(kind, 0) + 1
    return counts


# ---------- accounts and sessions ----------

def _account_dict(row: AccountRow) -> dict:
    return {"id": row.id, "email": row.email, "name": row.name, "role": row.role, "user_id": row.user_id,
            "password_hash": row.password_hash}


def create_account(email: str, name: str, password_hash: str, role: str, user_id: str,
                   db_url: str | None = None) -> dict | None:
    """Create a login and its `users` row. Returns None when the email is already registered."""
    with session_scope(db_url) as s:
        if s.scalar(select(AccountRow).where(AccountRow.email == email)) is not None:
            return None
        s.add(User(id=user_id, name=name))
        s.flush()
        row = AccountRow(email=email, name=name, password_hash=password_hash, role=role, user_id=user_id)
        s.add(row)
        s.flush()
        return _account_dict(row)


def account_by_email(email: str, db_url: str | None = None) -> dict | None:
    with session_scope(db_url) as s:
        row = s.scalar(select(AccountRow).where(AccountRow.email == email))
        return _account_dict(row) if row else None


def add_session(token_hash: str, account_id: int, days: int, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        s.add(SessionRow(token_hash=token_hash, account_id=account_id, expires_at=datetime.now(UTC) + timedelta(days=days)))


def account_for_session(token_hash: str, db_url: str | None = None) -> dict | None:
    """The account behind a session token, or None if the session is unknown or expired."""
    with session_scope(db_url) as s:
        sess = s.get(SessionRow, token_hash)
        if sess is None:
            return None
        expires = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=UTC)  # SQLite drops tz
        if expires < datetime.now(UTC):
            s.delete(sess)
            return None
        row = s.get(AccountRow, sess.account_id)
        return _account_dict(row) if row else None


def delete_session(token_hash: str, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        sess = s.get(SessionRow, token_hash)
        if sess is not None:
            s.delete(sess)


def set_password(account_id: int, password_hash: str, db_url: str | None = None) -> None:
    with session_scope(db_url) as s:
        row = s.get(AccountRow, account_id)
        if row is not None:
            row.password_hash = password_hash


def delete_other_sessions(account_id: int, keep_token_hash: str | None, db_url: str | None = None) -> int:
    """Sign an account out everywhere except the session `keep_token_hash` (None signs out all). Returns the count."""
    with session_scope(db_url) as s:
        rows = s.scalars(select(SessionRow).where(SessionRow.account_id == account_id)).all()
        gone = [r for r in rows if r.token_hash != keep_token_hash]
        for r in gone:
            s.delete(r)
        return len(gone)


def list_students(db_url: str | None = None) -> list[dict]:
    """Every student account, newest first (for the teacher view)."""
    with session_scope(db_url) as s:
        rows = s.scalars(select(AccountRow).where(AccountRow.role == "student").order_by(AccountRow.created_at.desc()))
        return [{k: v for k, v in _account_dict(r).items() if k != "password_hash"} for r in rows]


# ---------- email verification ----------

def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value  # SQLite drops tz


def email_verified(account_id: int, db_url: str | None = None) -> bool:
    with session_scope(db_url) as s:
        row = s.get(EmailVerificationRow, account_id)
        return bool(row and row.verified_at)


def save_email_code(account_id: int, code_hash: str, minutes: int, db_url: str | None = None) -> None:
    """Store a new code (replacing any older one) and reset the wrong-guess counter."""
    now = datetime.now(UTC)
    with session_scope(db_url) as s:
        row = s.get(EmailVerificationRow, account_id) or EmailVerificationRow(account_id=account_id)
        row.code_hash, row.expires_at, row.sent_at, row.attempts = code_hash, now + timedelta(minutes=minutes), now, 0
        s.add(row)


def last_code_sent(account_id: int, db_url: str | None = None) -> datetime | None:
    with session_scope(db_url) as s:
        row = s.get(EmailVerificationRow, account_id)
        return _aware(row.sent_at) if row else None


def check_email_code(account_id: int, code_hash: str, max_attempts: int, db_url: str | None = None) -> str:
    """"ok" (now verified), "wrong", "expired", "locked" (too many wrong guesses) or "none" (no code sent)."""
    with session_scope(db_url) as s:
        row = s.get(EmailVerificationRow, account_id)
        if row is None or not row.code_hash:
            return "none"
        if row.attempts >= max_attempts:
            return "locked"
        if _aware(row.expires_at) < datetime.now(UTC):
            return "expired"
        if not hmac.compare_digest(row.code_hash, code_hash):
            row.attempts += 1
            return "locked" if row.attempts >= max_attempts else "wrong"
        row.verified_at, row.code_hash = datetime.now(UTC), None  # one use only
        return "ok"
