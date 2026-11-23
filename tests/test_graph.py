"""End-to-end graph tests with fake routers, agents and judge (no network, no API keys)."""

from datetime import date, timedelta
from functools import partial

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.core.schemas import AnswerGrade, Route
from app.db import crud
from app.graph import supervisor
from app.graph.agents import interview_graph, planner_agent
from app.graph.builder import build_graph
from app.graph.state import MAX_HOPS
from app.rag import chains
from app.tools import planner_tools, rag_tools


class FnRouter:
    """Router stand-in: decides from the state summary prompt via a plain function."""

    def __init__(self, decide):
        self.decide, self.calls = decide, 0

    def invoke(self, prompt):
        self.calls += 1
        return Route(reasoning="test", next_agent=self.decide(str(prompt), self.calls))


def fake_agent(name: str, calls: list):
    def node(state):
        calls.append(name)
        return {"messages": [AIMessage(content=f"{name} done", name=name)]}
    return node


def user_spoke_last(prompt: str) -> bool:
    """True when the newest conversation line in the supervisor prompt is the user's."""
    lines = [ln for ln in prompt.splitlines() if ln.startswith(("user: ", "agent:"))]
    return bool(lines) and lines[-1].startswith("user: ")


def on_user_turn(agent: str) -> FnRouter:
    """Route to `agent` on the user's message, then FINISH once an agent has replied."""
    return FnRouter(lambda prompt, n: agent if user_spoke_last(prompt) else "FINISH")


def run(graph, text, thread="t1", **state):
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 80}
    return graph.invoke({"messages": [HumanMessage(text)], "user_id": "u1", **state}, config), config


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    def unavailable(*a, **k):
        raise RuntimeError("no LLM in tests")
    monkeypatch.setattr("app.core.llm.get_llm", unavailable)


# ---------- supervisor ----------

def test_keyword_route():
    assert supervisor.keyword_route("Take a mock interview for TCS") == "interview"
    assert supervisor.keyword_route("make me a 30 day plan") == "planner"
    assert supervisor.keyword_route("score my resume") == "resume"
    assert supervisor.keyword_route("check my leetcode") == "coding"
    assert supervisor.keyword_route("What does Zoho ask?") == "company_qa"


def test_hop_limit_stops_ping_pong():
    calls: list[str] = []
    router = FnRouter(lambda prompt, n: "resume" if n % 2 else "coding")
    graph = build_graph(InMemorySaver(), router=router,
                        nodes={"resume": fake_agent("resume", calls), "coding": fake_agent("coding", calls)})
    result, _ = run(graph, "analyse my profile")
    assert len(calls) == MAX_HOPS
    assert result["route_reason"].startswith("Hop limit")


def test_hops_reset_each_user_turn():
    calls: list[str] = []
    graph = build_graph(InMemorySaver(), router=on_user_turn("coding"),
                        nodes={"coding": fake_agent("coding", calls)})
    run(graph, "first")
    result, _ = run(graph, "second")
    assert calls == ["coding", "coding"] and result["hops"] == 2


def test_same_agent_twice_is_blocked():
    calls: list[str] = []
    graph = build_graph(InMemorySaver(), router=FnRouter(lambda p, n: "coding"), nodes={"coding": fake_agent("coding", calls)})
    result, _ = run(graph, "check my leetcode")
    assert calls == ["coding"] and "blocked" in result["route_reason"]


def test_router_failure_falls_back_to_keywords():
    calls: list[str] = []
    graph = build_graph(InMemorySaver(), nodes={"coding": fake_agent("coding", calls)})  # get_llm raises
    result, _ = run(graph, "analyse my leetcode profile")
    assert calls == ["coding"] and result["next_agent"] == "FINISH"


# ---------- planner approval ----------

@pytest.fixture
def planner_graph(monkeypatch, tmp_path):
    monkeypatch.setattr(planner_agent, "company_emphasis", lambda companies: "")
    monkeypatch.setattr(planner_agent, "write_ics", partial(planner_tools.write_ics, export_dir=tmp_path))
    return build_graph(InMemorySaver(), router=on_user_turn("planner"))


PROFILE = {"name": "Asha", "target_companies": ["Acme Corp"], "target_roles": ["SDE"],
           "placement_date": str(date.today() + timedelta(days=15)), "hours_per_day": 3}


def test_plan_needs_approval_then_saves(planner_graph, tmp_path):
    result, config = run(planner_graph, "make me a study plan", user_profile=PROFILE)
    payload = result["__interrupt__"][0].value
    assert payload["type"] == "plan_approval" and payload["plan"]
    assert set(payload["missing_reports"]) == {"ats", "github", "coding"}
    assert not result.get("study_plan")  # nothing saved before approval

    result = planner_graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["study_plan"] == payload["plan"] and result["pending_plan"] is None
    assert (tmp_path / "u1" / "plan.ics").exists()
    assert crud.latest_plan("u1")["approved"] is True
    assert "approved" in result["messages"][-1].content


def test_plan_edit_regenerates_then_reject(planner_graph):
    result, config = run(planner_graph, "make me a 10 day plan", user_profile=PROFILE)
    assert result["__interrupt__"][0].value["summary"]["days"] == 10
    result = planner_graph.invoke(Command(resume={"action": "edit", "instructions": "more DP"}), config)
    assert result["__interrupt__"][0].value["type"] == "plan_approval"  # asked again with a new plan
    assert planner_graph.get_state(config).values["pending_plan"]["edits"] == 1
    result = planner_graph.invoke(Command(resume={"action": "reject"}), config)
    assert result["pending_plan"] is None and not result.get("study_plan")
    assert crud.latest_plan("u1") is None


def test_plan_without_date_asks_for_it(planner_graph):
    result, _ = run(planner_graph, "make me a study plan", user_profile={"name": "Asha"})
    assert "__interrupt__" not in result and "placement date" in result["messages"][-1].content


# ---------- interview ----------

def fake_grade(question, answer, context, mode, company, round):
    score = 1 if len(answer) < 10 else 4
    return AnswerGrade(reasoning="r", correctness=score, depth=score, clarity=score, structure=score, overall=float(score),
                       strengths=["clear"], improvements=["add complexity"], model_answer="m", citations=[])


@pytest.fixture
def interview_setup(retriever, monkeypatch):
    monkeypatch.setattr(interview_graph, "get_retriever", lambda: retriever)
    monkeypatch.setattr(rag_tools, "get_retriever", lambda: retriever)
    monkeypatch.setattr(chains, "load_aliases", lambda: {"acme": "Acme Corp", "globex": "Globex"})
    router = on_user_turn("interview")
    return build_graph(InMemorySaver(), router=router, grader=fake_grade)


def test_parse_request(monkeypatch):
    monkeypatch.setattr(chains, "load_aliases", lambda: {"acme": "Acme Corp"})
    out = interview_graph.parse_request("HR mock interview for Acme, 3 questions", {}, ["Acme Corp"])
    assert out == {"company": "Acme Corp", "round": "hr", "mode": "hr", "n": 3, "role": None}
    out = interview_graph.parse_request("interview me", {"target_companies": ["Globex"]}, [])
    assert out["company"] == "Globex" and out["mode"] == "technical" and out["n"] == 5
    out = interview_graph.parse_request("mock interview for the Data Analyst role at Acme", {"target_roles": ["SDE"]},
                                        ["Acme Corp"])
    assert out["role"] == "Data Analyst"  # the message wins over the profile
    assert interview_graph.parse_request("interview me", {"target_roles": ["SDE"]}, [])["role"] == "SDE"


def test_three_question_interview(interview_setup):
    graph = interview_setup
    result, config = run(graph, "Take a mock interview for Acme with 3 questions")
    answers = ["A detailed answer about reversing pointers iteratively in O(n).", "no", "Another long, structured answer."]
    asked = []
    for i, ans in enumerate(answers):
        payload = result["__interrupt__"][0].value
        assert payload["type"] == "interview_question" and payload["total"] == 3
        assert (payload["last_grade"] is None) == (i == 0)  # structured grade of the previous answer
        asked.append(payload["question"])
        result = graph.invoke(Command(resume=ans), config)
    assert "__interrupt__" not in result
    summary = result["interview_session"]["summary"]
    assert summary["answered"] == 3 and summary["average"] == 3.0  # (4 + 1 + 4) / 3
    assert len(set(asked)) == 3
    assert any(not q["generated"] for q in result["interview_session"]["questions"])  # real questions used
    history = crud.list_interviews("u1")
    assert len(history[0]["answers"]) == 3 and history[0]["summary"]["average"] == 3.0
    assert result["messages"][-1].name == "interview" and "Interview report" in result["messages"][-1].content
    # The last answer's feedback rides on the report, since no further question carries it.
    assert result["messages"][-1].additional_kwargs["last_grade"]["overall"] == 4


def test_interview_stop_early_and_compare(interview_setup):
    graph = interview_setup
    result, config = run(graph, "mock interview Acme 2 questions", thread="a")
    for ans in ["a long enough answer one", "a long enough answer two"]:
        result = graph.invoke(Command(resume=ans), config)
    result, config = run(graph, "mock interview Acme 2 questions", thread="b")
    result = graph.invoke(Command(resume="no"), config)
    result = graph.invoke(Command(resume="stop"), config)
    summary = result["interview_session"]["summary"]
    assert summary["answered"] == 1 and summary["previous_average"] == 4.0 and summary["change"] == -3.0
    assert "down 3.0" in result["messages"][-1].content
    assert result["messages"][-1].additional_kwargs["last_grade"] is None  # already shown before "stop"


def test_final_agents_finish_without_router_call():
    calls: list[str] = []
    router = FnRouter(lambda p, n: "company_qa")
    graph = build_graph(InMemorySaver(), router=router, nodes={"company_qa": fake_agent("company_qa", calls)})
    result, _ = run(graph, "What does Zoho ask?")
    assert calls == ["company_qa"] and router.calls == 1  # only the first routing decision used the LLM
    assert result["next_agent"] == "FINISH"


@pytest.mark.parametrize("text", ["hi", "Hello!", "good morning", "hey there", "thanks a lot", "how are you?"])
def test_greetings_get_a_friendly_reply_without_routing(text):
    router = FnRouter(lambda p, n: "company_qa")
    graph = build_graph(InMemorySaver(), router=router, nodes={"company_qa": fake_agent("company_qa", [])})
    result, _ = run(graph, text, user_profile={"name": "Asha Rao"})
    reply = result["messages"][-1]
    assert router.calls == 0 and reply.name == "assistant" and "Asha" in reply.content


@pytest.mark.parametrize("text", ["hi, what does Zoho ask in round 2?", "good morning, make my plan", "hello world program in C"])
def test_greeting_with_a_task_is_routed(text):
    assert not supervisor.is_small_talk(text)


def test_router_finish_on_user_turn_still_replies():
    router = FnRouter(lambda p, n: "FINISH")
    graph = build_graph(InMemorySaver(), router=router)
    result, _ = run(graph, "hmm interesting, nice to meet you all")
    assert result["messages"][-1].name == "assistant" and result["messages"][-1].content


def test_small_talk_uses_llm_reply_when_available():
    class Fake:
        def invoke(self, prompt):
            assert "morning" in prompt or "evening" in prompt or "afternoon" in prompt or "night" in prompt
            return AIMessage(content="Good morning! Ready for some prep?")
    reply = supervisor.small_talk_reply({"messages": [HumanMessage("good morning")]}, llm=Fake())
    assert reply.content == "Good morning! Ready for some prep?"


def test_page_action_skips_the_router():
    calls: list[str] = []
    router = FnRouter(lambda p, n: "company_qa")
    graph = build_graph(InMemorySaver(), router=router, nodes={"resume": fake_agent("resume", calls)})
    result, _ = run(graph, "Score my resume", action={"kind": "ats"})
    assert calls == ["resume"] and router.calls == 0 and result["next_agent"] == "FINISH"


def test_quick_ats_runs_the_fixed_pipeline(monkeypatch):
    from app.core.schemas import ResumeData
    from app.graph.agents import quick_ats as qa
    from app.tools.resume_tools import JDKeywords

    resume = ResumeData(name="A", email=None, phone=None, skills=["python"], raw_text="python sql", page_count=1)
    monkeypatch.setattr(qa, "parse_resume_file", lambda path: resume)
    monkeypatch.setattr(qa, "find_jd", lambda c, r: {"jd_text": "need python and docker", "source_url": "u", "note": ""})
    monkeypatch.setattr(qa, "get_jd_keywords", lambda jd: JDKeywords(keywords=["python", "docker"]))
    monkeypatch.setattr(qa.rewrite_bullets, "func", lambda *a: {"rewrites": [{"original": "x", "improved": "y", "reason": "z"}]})
    monkeypatch.setattr("app.tools.resume_tools.semantic_score", lambda a, b: 50.0)
    monkeypatch.setattr(qa, "save_report", lambda *a: None)
    out = qa.quick_ats({"resume_path": "r.pdf", "user_id": "u1"}, {"kind": "ats", "company": "Acme"})
    assert out["ats_report"]["missing_keywords"] == ["docker"]
    assert out["ats_report"]["rewritten_bullets"][0]["improved"] == "y"
    assert "ATS score" in out["messages"][0].content and "docker" in out["messages"][0].content


def test_quick_ats_without_resume_asks_for_upload():
    from app.graph.agents.quick_ats import quick_ats

    assert "Upload your resume" in quick_ats({}, {"kind": "ats"})["messages"][0].content


def test_interview_questions_are_written_in_parallel():
    import threading
    from types import SimpleNamespace

    barrier = threading.Barrier(3, timeout=5)  # only passes if all three calls are running at the same time

    class Together:
        def invoke(self, prompt):
            barrier.wait()
            n = prompt.rsplit("question ", 1)[1].split(" ")[0]
            return SimpleNamespace(question=f"Q{n}?", topic=f"t{n}")

    setup = {"company": "Acme", "round": "technical", "mode": "technical", "role": None}
    out = interview_graph.generate_questions(setup, [], 3, llm=Together())
    assert [q["question"] for q in out] == ["Q1?", "Q2?", "Q3?"]
