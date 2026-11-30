"""Shared fixtures: an offline knowledge base (hash embeddings, in-memory Chroma)."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def logins_off(monkeypatch):
    """Most tests exercise the app without signing in; tests/test_auth.py switches logins back on."""
    monkeypatch.setattr("app.api.auth.auth_enabled", lambda: False)


@pytest.fixture
def kb_chunks(monkeypatch):
    """Chunks built from tests/fixtures/kb with the real chunkers."""
    from app.rag import ingest

    aliases = json.loads((FIXTURES / "kb_aliases.json").read_text())
    monkeypatch.setattr(ingest, "load_aliases", lambda: {k.lower(): v for k, v in aliases.items()})
    monkeypatch.setattr(ingest, "PROJECT_ROOT", FIXTURES)
    docs = ingest.load_documents(raw_dir=FIXTURES / "kb")
    return [c for d in docs for c in ingest.chunk_document(d)]


@pytest.fixture
def retriever(kb_chunks):
    """HybridRetriever over the fixture chunks, using an in-memory Chroma collection."""
    import uuid

    import chromadb

    from app.rag.embeddings import HashEmbedder
    from app.rag.retriever import HybridRetriever

    embedder = HashEmbedder()
    client = chromadb.EphemeralClient()
    col = client.create_collection(f"test_{uuid.uuid4().hex}", metadata={"hnsw:space": "cosine"})
    col.add(ids=[c.chunk_id for c in kb_chunks], documents=[c.text for c in kb_chunks],
            metadatas=[c.metadata for c in kb_chunks], embeddings=embedder.embed_documents([c.text for c in kb_chunks]))
    return HybridRetriever(chunks=kb_chunks, collection=col, embedder=embedder)


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Every test gets its own cache dir and database, no retry sleeps, and no real .env keys."""
    import app.core.cache as cache_mod
    from app.core.config import get_settings

    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("EMBEDDING_MODEL", "hash")
    monkeypatch.setenv("RERANKER_MODEL", "none")
    monkeypatch.setenv("GITHUB_TOKEN", "")
    monkeypatch.setenv("ADZUNA_APP_ID", "")
    monkeypatch.setenv("ADZUNA_APP_KEY", "")
    monkeypatch.setenv("CALENDARIFIC_API_KEY", "")
    monkeypatch.setenv("SMTP_HOST", "")  # no real mail, and no DNS lookups, from tests
    monkeypatch.setenv("EMAIL_CHECK_DOMAIN", "false")
    monkeypatch.setenv("BREVO_API_KEY", "")
    monkeypatch.setattr(cache_mod, "_cache", None)
    monkeypatch.setattr("app.tools.common.time.sleep", lambda s: None)
    get_settings.cache_clear()
    from app.rag.embeddings import get_embedder

    get_embedder.cache_clear()
    yield
    get_settings.cache_clear()


class FakeStructuredLLM:
    """Stands in for a chat model: `.with_structured_output(X).invoke(prompt)` returns a canned object."""

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.prompts: list[str] = []

    def with_structured_output(self, _schema):
        return self

    def invoke(self, prompt):
        self.prompts.append(str(prompt))
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


@pytest.fixture
def fake_llm(monkeypatch):
    """Usage: llm = fake_llm(obj1, obj2); the next get_llm() calls return objects in order."""

    def install(*outputs):
        llm = FakeStructuredLLM(outputs)
        monkeypatch.setattr("app.core.llm.get_llm", lambda purpose="agent", temperature=None: llm)
        return llm

    return install


@pytest.fixture
def resume_pdf(tmp_path):
    """A one-page text PDF resume generated on the fly with reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    path = tmp_path / "resume.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    lines = ["Asha Rao", "asha@example.com | +91 98765 43210", "Education: B.Tech CSE, 2026, CGPA 8.4",
             "Skills: Python, Java, SQL, React, Git", "Projects: Campus Cart - built a REST API with FastAPI for 500 users",
             "Worked on a chatbot using Python"]
    for i, line in enumerate(lines):
        c.drawString(72, 800 - 20 * i, line)
    c.save()
    return path


@pytest.fixture
def sample_resume():
    from app.core.schemas import Experience, Project, ResumeData

    return ResumeData(
        name="Asha Rao", email="asha@example.com", phone="+91 98765 43210",
        education=["B.Tech CSE, 2026"], skills=["Python", "JS", "Postgres", "Git"],
        projects=[Project(name="Campus Cart", tech_stack=["FastAPI"],
                          bullets=["Built a REST API with FastAPI serving 500 users", "Worked on the login page"])],
        experience=[Experience(title="Intern", organization="Acme", bullets=["Helped the team with testing"])],
        raw_text="Asha Rao Python JavaScript PostgreSQL Git REST API FastAPI", page_count=1)


@pytest.fixture
def site(monkeypatch, tmp_path):
    """The real app with logins on, an empty database and a known teacher code."""
    from fastapi.testclient import TestClient

    from app.api import auth
    from app.api.main import app
    from app.api.ratelimit import RateLimiter
    from app.api.routes import auth as auth_routes
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/auth.db")
    monkeypatch.setattr(settings, "teacher_code", "teach-123")
    monkeypatch.setattr(auth, "auth_enabled", lambda: True)
    monkeypatch.setattr(auth_routes, "login_limiter", RateLimiter(limit=1000))
    return lambda: TestClient(app)  # each client has its own cookie jar, like a separate browser
