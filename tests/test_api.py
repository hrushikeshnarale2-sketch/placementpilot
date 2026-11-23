"""API tests: real FastAPI routes, fake graph models (no network, no keys)."""

import json
from datetime import date, timedelta
from functools import partial

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.api import deps
from app.api.main import app
from app.api.ratelimit import RateLimiter
from app.api.routes import chat as chat_routes
from app.api.routes import progress as progress_routes
from app.api.routes import upload as upload_routes
from app.core.schemas import Route
from app.graph.agents import planner_agent
from app.graph.builder import build_graph
from app.tools import planner_tools

PROFILE = {"user_id": "u1", "name": "Asha", "branch": "CSE", "grad_year": 2027, "target_companies": ["Acme Corp"],
           "target_roles": ["SDE"], "placement_date": str(date.today() + timedelta(days=12)), "hours_per_day": 3}


class OnUserTurn:
    """Fake router: send the user's message to `agent`; FINISH once an agent has answered."""

    def __init__(self, agent):
        self.agent = agent

    def invoke(self, prompt):
        lines = [ln for ln in str(prompt).splitlines() if ln.startswith(("user: ", "agent:"))]
        user_last = bool(lines) and lines[-1].startswith("user: ")
        return Route(reasoning="test", next_agent=self.agent if user_last else "FINISH")


def streaming_qa(state):
    """Stands in for company_qa: streams tokens through a tagged LLM call, like the real chain."""
    llm = GenericFakeChatModel(messages=iter([AIMessage("TCS has three rounds [1]")]))
    text = llm.invoke("q", config={"tags": ["stream"]}).content
    return {"messages": [AIMessage(content=text, name="company_qa", additional_kwargs={"citations": [{"n": 1}]})]}


def parse(body: str) -> list[tuple[str, dict]]:
    events = []
    for frame in body.strip().split("\n\n"):
        name = frame.split("\n")[0].removeprefix("event: ")
        data = json.loads(frame.split("\n")[1].removeprefix("data: "))
        events.append((name, data))
    return events


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.llm.get_llm", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no LLM")))
    monkeypatch.setattr(upload_routes, "UPLOAD_DIR", tmp_path / "uploads")
    ics = partial(planner_tools.write_ics, export_dir=tmp_path / "exports")
    monkeypatch.setattr(planner_agent, "write_ics", ics)
    monkeypatch.setattr(progress_routes, "write_ics", ics)
    monkeypatch.setattr(planner_agent, "company_emphasis", lambda companies: "")
    monkeypatch.setattr(chat_routes, "chat_limiter", RateLimiter(limit=1000))  # tests send many messages
    monkeypatch.setattr(chat_routes, "chat_daily_limiter", RateLimiter(limit=1000))

    def use(agent, nodes=None):
        graph = build_graph(InMemorySaver(), router=OnUserTurn(agent), nodes=nodes)
        app.dependency_overrides[deps.get_graph] = lambda: graph
        return TestClient(app)

    yield use
    app.dependency_overrides.clear()


def test_health_and_profile(client):
    c = client("company_qa")
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/profile/u1").status_code == 404
    assert c.post("/profile", json=PROFILE).status_code == 200
    assert c.get("/profile/u1").json()["target_companies"] == ["Acme Corp"]
    assert c.post("/profile", json={**PROFILE, "hours_per_day": 0}).status_code == 422


def test_upload_resume(client, resume_pdf):
    c = client("resume")
    with open(resume_pdf, "rb") as f:
        r = c.post("/upload/resume", data={"user_id": "u1"}, files={"file": ("../../evil name.pdf", f, "application/pdf")})
    assert r.status_code == 200
    path = r.json()["file_path"]
    assert path.endswith("evil_name.pdf") and "/u1/" in path.replace("\\", "/")
    bad = c.post("/upload/resume", data={"user_id": "u1"}, files={"file": ("cv.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 400
    assert c.post("/upload/resume", data={"user_id": "../x"}, files={"file": ("a.pdf", b"%PDF")}).status_code == 400


def test_chat_streams_agent_tokens_message_final(client):
    c = client("company_qa", nodes={"company_qa": streaming_qa})
    events = parse(c.post("/chat", json={"user_id": "u1", "message": "TCS process?"}).text)
    names = [e for e, _ in events]
    assert names[0] == "agent" and events[0][1]["agent"] == "company_qa"
    assert "token" in names
    assert "".join(d["text"] for e, d in events if e == "token") == "TCS has three rounds [1]"
    message = next(d for e, d in events if e == "message")
    assert message["agent"] == "company_qa" and message["citations"] == [{"n": 1}]
    assert events[-1] == ("final", {"thread_id": "u1", "interrupted": False})


def test_plan_approval_flow_and_ics(client):
    c = client("planner")
    c.post("/profile", json=PROFILE)
    events = parse(c.post("/chat", json={"user_id": "u1", "message": "make me a 7 day plan"}).text)
    interrupt = next(d for e, d in events if e == "interrupt")
    assert interrupt["type"] == "plan_approval" and events[-1][1]["interrupted"] is True
    assert c.get("/plan/u1").status_code == 404  # nothing saved before approval

    events = parse(c.post("/resume_graph", json={"user_id": "u1", "value": {"action": "approve"}}).text)
    assert "approved" in next(d for e, d in events if e == "message")["content"]
    plan = c.get("/plan/u1").json()
    assert plan["approved"] and len(plan["plan"]) == len(interrupt["plan"])
    r = c.patch("/plan/u1/tasks/0", json={"done": True})
    assert r.json()["completion"] > 0
    assert c.patch("/plan/u1/tasks/999", json={"done": True}).status_code == 404
    ics = c.get("/plan/u1.ics")
    assert ics.status_code == 200 and "BEGIN:VCALENDAR" in ics.text
    assert c.get("/progress/u1").json()["plan_completion"] > 0


def test_companies_list(client):
    names = client("company_qa").get("/companies").json()
    assert "TCS" in names and "Generic" not in names
    assert names == sorted(names, key=str.lower)


def test_warm_up_never_raises(monkeypatch):
    """A broken model load during warm-up is logged, not raised (the server must still start)."""
    from app.api import main

    def boom():
        raise RuntimeError("model download failed")

    monkeypatch.setattr("app.rag.retriever.get_retriever", boom)
    main.warm_up_models()


def test_security_headers_on_pages_and_api():
    """Every response carries the browser security headers; pages get a strict CSP."""
    for path in ("/health", "/"):
        res = TestClient(app).get(path)
        assert res.headers["X-Content-Type-Options"] == "nosniff"
        assert "script-src 'self'" in res.headers["Content-Security-Policy"]
        assert "frame-ancestors" in res.headers["Content-Security-Policy"]


def test_pages_have_clean_addresses():
    """/chat serves chat.html; old .html links redirect to the clean address and keep the query."""
    web = TestClient(app, follow_redirects=False)
    page = web.get("/chat")
    assert page.status_code == 200 and "text/html" in page.headers["content-type"]
    old = web.get("/chat.html?q=hi")
    assert old.status_code == 301 and old.headers["location"] == "/chat?q=hi"
    assert web.get("/index.html").headers["location"] == "/"
    assert web.get("/styles.css").status_code == 200
    assert web.get("/nope").status_code == 404


def test_postgres_urls_use_psycopg_driver():
    from app.db.base import _resolve_url

    assert _resolve_url("postgres://u:p@h/db").startswith("postgresql+psycopg://u:p@h/db")
    assert _resolve_url("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert _resolve_url("sqlite:///:memory:") == "sqlite:///:memory:"


def test_jobs_endpoint_explains_missing_keys():
    """Without Adzuna keys the page gets a clear 503 with the setup hint, not a crash."""
    from fastapi.testclient import TestClient

    from app.api.main import app

    r = TestClient(app).get("/jobs", params={"role": "Software Engineer"})
    assert r.status_code == 503 and "ADZUNA_APP_KEY" in r.json()["detail"]


def test_slow_stream_gets_keepalive_pings():
    import threading

    from app.api.sse import with_keepalive

    def slow():
        threading.Event().wait(0.25)  # not time.sleep, which the test setup makes instant
        yield "event: final\ndata: {}\n\n"

    frames = list(with_keepalive(slow(), every_s=0.1))
    assert frames[0] == ": ping\n\n" and frames[-1].startswith("event: final")
