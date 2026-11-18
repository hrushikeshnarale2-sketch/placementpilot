"""SQLAlchemy engine and session factory. SQLite by default; Postgres works via DATABASE_URL."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import PROJECT_ROOT, get_settings


class Base(DeclarativeBase):
    """Base class for all ORM models."""


def _resolve_url(url: str) -> str:
    """Make relative SQLite paths relative to the project root, and create the folder."""
    # Neon, Supabase and Render hand out postgres:// or postgresql:// URLs; use the psycopg 3 driver for both.
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            return "postgresql+psycopg://" + url[len(scheme):]
    prefix = "sqlite:///"
    if url.startswith(prefix) and not url.startswith(prefix + "/") and ":memory:" not in url:
        path = PROJECT_ROOT / url[len(prefix):]
        path.parent.mkdir(parents=True, exist_ok=True)
        return prefix + str(path)
    return url


def get_engine(url: str | None = None) -> Engine:
    """Engine for DATABASE_URL (or an explicit URL, e.g. in tests). Creates tables on first use."""
    return _engine_for(_resolve_url(url or get_settings().database_url))


@lru_cache
def _engine_for(resolved: str) -> Engine:
    """One engine per database URL (cached by the resolved URL, so changing DATABASE_URL takes effect)."""
    connect_args = {"check_same_thread": False} if resolved.startswith("sqlite") else {}
    # pool_pre_ping: free Postgres hosts close idle connections; reconnect instead of erroring.
    engine = create_engine(resolved, connect_args=connect_args, pool_pre_ping=True)
    from app.db import models  # noqa: F401 - register tables

    Base.metadata.create_all(engine)
    return engine


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    """Transactional session: commit on success, roll back on error."""
    session = sessionmaker(bind=get_engine(url), expire_on_commit=False)()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
