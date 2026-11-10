"""Mock Interview Coach (Part A4 F6) as a LangGraph subgraph.

    prepare -> ask -> grade -> ask -> ... -> summarise -> END

- `prepare` reads company / round / mode / number of questions from the request (rules, no LLM),
  pulls real questions from the knowledge base and tops up with LLM-written ones (marked generated).
- `ask` pauses the graph with `interrupt()` until the student answers. It is its own node because
  a resumed node re-runs from the top: anything before `interrupt()` must be cheap and repeatable.
- `grade` runs the LLM judge (scores are averaged in Python) and stores the answer in the DB.
- `summarise` builds the end-of-session report with numbers computed in Python.

Resume value for the interrupt: the answer text (or {"answer": "..."}). "stop" ends the session early.
"""

import re
from collections import defaultdict

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.schemas import InterviewQuestion
from app.db import crud
from app.graph.context import last_human
from app.graph.state import PilotState
from app.rag.chains import detect_company
from app.rag.retriever import get_retriever
from app.tools import interview_tools
from app.tools.rag_tools import company_questions

log = get_logger(__name__)

DEFAULT_N, MAX_N = 5, 10
STOP_WORDS = re.compile(r"^\s*(stop|end|quit|exit|end interview|stop interview)\s*[.!]?\s*$", re.I)
ROUND_WORDS: list[tuple[str, str]] = [
    (r"\bhr\b|behaviou?ral", "hr"), (r"managerial|manager", "managerial"),
    (r"\b(oa|online assessment|online test)\b", "oa"), (r"\bcoding\b|\bdsa\b", "coding"),
    (r"aptitude", "aptitude"), (r"technical|tech\b", "technical"),
]
# Used only when the knowledge base and the LLM both fail, so a session can still run.
FALLBACK_QUESTIONS = {
    "hr": [("Tell me about yourself.", "hr"), ("Why do you want to join us?", "hr"),
           ("Describe a challenge you faced in a team project and how you handled it.", "hr"),
           ("What are your strengths and weaknesses?", "hr"), ("Where do you see yourself in five years?", "hr")],
    "technical": [("Explain the four pillars of OOP with an example.", "oops"),
                  ("What is the difference between a process and a thread?", "os"),
                  ("Explain normalisation and why we need it.", "dbms"),
                  ("How would you detect a cycle in a linked list? Give the complexity.", "linked list"),
                  ("What happens when you type a URL in the browser?", "cn")],
}


# ---------- setup ----------

def parse_request(text: str, profile: dict, known: list[str]) -> dict:
    """Company, round, mode and number of questions from the student's message (rules, deterministic)."""
    lowered = text.lower()
    company = detect_company(text, known)
    targets = profile.get("target_companies") or []
    round_ = next((r for pattern, r in ROUND_WORDS if re.search(pattern, lowered)), "technical")
    m = re.search(r"(\d{1,2})\s*(questions?|qs?)\b", lowered)
    n = min(max(int(m.group(1)), 1), MAX_N) if m else DEFAULT_N
    mode = "hr" if round_ == "hr" else ("company_specific" if company else "technical")
    return {"company": company or (targets[0] if targets else "General"), "round": round_, "mode": mode, "n": n}


QUESTION_START = re.compile(r"^(what|why|how|when|which|explain|write|implement|design|difference|find|tell|describe|"
                            r"given|reverse|check|can|is|are|does|define|compare|print|count|detect|sort)\b", re.I)


def looks_like_question(text: str) -> bool:
    """Real questions ("Explain...", "...?") rather than notes such as "Projects and internships"."""
    return text.rstrip().endswith("?") or bool(QUESTION_START.match(text.strip()))


def pick_questions(items: list[dict], n: int) -> list[dict]:
    """Interview-sized, de-duplicated questions, spreading across topics first; real questions before notes."""
    seen, by_topic = set(), defaultdict(list)
    items = sorted(items, key=lambda q: not looks_like_question(q["question"]))  # stable: keeps retrieval order
    for q in items:
        text = q["question"].strip()
        key = re.sub(r"\W+", " ", text.lower())[:80]
        if not 15 < len(text) < 220 or text.count(". ") > 1 or key in seen:
            continue  # too short, or a round description rather than a question
        seen.add(key)
        topic = (q.get("topic_tags") or ["general"])[0]
        by_topic[topic].append({"question": text, "topic": topic, "source_url": q.get("source_url", ""),
                                "title": q.get("title", ""), "generated": False})
    picked: list[dict] = []
    while len(picked) < n and any(by_topic.values()):
        for topic in list(by_topic):  # round-robin over topics
            if by_topic[topic] and len(picked) < n:
                picked.append(by_topic[topic].pop(0))
    return picked


def generate_questions(setup: dict, have: list[dict], count: int, llm=None) -> list[dict]:
    """Top up with LLM-written questions (prompt D5), each marked generated=True."""
    if count <= 0:
        return []
    out: list[dict] = []
    try:
        if llm is None:
            from app.core.llm import get_llm

            llm = get_llm("agent").with_structured_output(InterviewQuestion)
        context = "\n".join(f"[{i}] {q['question']}" for i, q in enumerate(have, 1)) or "(no retrieved questions)"
        for _ in range(count):
            asked = ", ".join(q["topic"] for q in have + out) or "none"
            q: InterviewQuestion = llm.invoke(render_prompt(
                "interview_agent", company=setup["company"], round=setup["round"], mode=setup["mode"],
                context=context, asked_topics=asked) + "\n\nPRODUCE A QUESTION now (a new one, not in the context).")
            out.append({"question": q.question, "topic": q.topic, "source_url": "", "title": "", "generated": True})
    except Exception as exc:  # noqa: BLE001
        log.warning("Question generation failed (%s); using the fallback pool.", exc)
    pool = FALLBACK_QUESTIONS["hr" if setup["mode"] == "hr" else "technical"]
    asked = {q["question"] for q in have + out}
    for text, topic in pool:
        if len(out) >= count:
            break
        if text not in asked:
            out.append({"question": text, "topic": topic, "source_url": "", "title": "", "generated": True})
    return out[:count]


def prepare_node(state: PilotState) -> dict:
    """Start a session: parse the request, fetch questions, open a DB record."""
    _, request = last_human(state.get("messages", []))
    setup = parse_request(request, state.get("user_profile") or {}, get_retriever().companies)
    items = []
    if setup["company"] != "General":
        try:
            items = company_questions(setup["company"], setup["round"], k=10)["questions"]
        except Exception as exc:  # noqa: BLE001
            log.warning("Question retrieval failed: %s", exc)
    questions = pick_questions(items, setup["n"])
    questions += generate_questions(setup, questions, setup["n"] - len(questions))
    session_id = None
    try:
        session_id = crud.start_interview(state.get("user_id", "demo"), setup["company"], setup["round"], setup["mode"])
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not record interview session: %s", exc)
    real = sum(not q["generated"] for q in questions)
    intro = (f"Starting a {setup['mode'].replace('_', ' ')} mock interview: {setup['company']}, {setup['round']} round, "
             f"{len(questions)} questions ({real} from real interview experiences). Type 'stop' to end early.")
    session = {**setup, "questions": questions, "answers": [], "index": 0, "session_id": session_id,
               "pending_answer": None, "done": False, "intro": intro}
    return {"interview_session": session, "messages": [AIMessage(content=intro, name="interview")]}


# ---------- loop ----------

def ask_node(state: PilotState) -> dict:
    """Pause until the student answers the current question."""
    s = state["interview_session"]
    q = s["questions"][s["index"]]
    reply = interrupt({"type": "interview_question", "question": q["question"], "topic": q["topic"],
                       "index": s["index"] + 1, "total": len(s["questions"]), "company": s["company"],
                       "source_url": q["source_url"], "generated": q["generated"],
                       # Shown with the question so the UI needn't wait for the subgraph to finish.
                       "intro": s["intro"] if s["index"] == 0 else None,
                       "feedback": feedback_text(s["answers"][-1]) if s["answers"] else None,
                       "last_grade": last_grade(s)})
    answer = reply.get("answer", "") if isinstance(reply, dict) else str(reply or "")
    if STOP_WORDS.match(answer):
        return {"interview_session": {**s, "done": True}}
    label = f"Q{s['index'] + 1}/{len(s['questions'])}: {q['question']}"
    return {"interview_session": {**s, "pending_answer": answer},
            "messages": [AIMessage(content=label, name="interview"), HumanMessage(content=answer)]}


def reference_context(question: str, mode: str) -> tuple[str, list[str]]:
    """Notes from the knowledge base for the judge, numbered [n], plus their source URLs."""
    try:
        filters = {"doc_type": "hr"} if mode == "hr" else {}
        result = get_retriever().search(question, filters, k=3)
    except Exception as exc:  # noqa: BLE001
        log.warning("Reference retrieval failed: %s", exc)
        return "", []
    if result.low_confidence or not result.chunks:
        return "", []
    text = "\n\n".join(f"[{i}] {c.metadata.get('title', '')}\n{c.text[:1200]}" for i, c in enumerate(result.chunks, 1))
    return text, [c.metadata.get("source_url", "") for c in result.chunks]


def grade_node(state: PilotState, grader=None) -> dict:
    """Grade the pending answer, store it, and move to the next question."""
    s = state["interview_session"]
    q, answer = s["questions"][s["index"]], s["pending_answer"] or ""
    context, urls = reference_context(q["question"], s["mode"])
    grader = grader or interview_tools.grade
    try:
        result = grader(q["question"], answer, context, s["mode"], s["company"], s["round"]).model_dump()
    except Exception as exc:  # noqa: BLE001
        log.error("Grading failed: %s", exc)
        result = {"error": f"Grading failed: {exc}", "overall": None}
    if s.get("session_id"):
        try:
            crud.add_answer(s["session_id"], q["question"], answer, result)
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not store answer: %s", exc)
    entry = {"question": q["question"], "topic": q["topic"], "answer": answer, "grade": result, "sources": urls}
    index = s["index"] + 1
    session = {**s, "answers": s["answers"] + [entry], "index": index, "pending_answer": None,
               "done": index >= len(s["questions"])}
    return {"interview_session": session, "messages": [AIMessage(content=feedback_text(entry), name="interview")]}


def last_grade(s: dict) -> dict | None:
    """The previous answer's grade, so the UI can draw score tiles instead of parsing text."""
    if not s["answers"]:
        return None
    a = s["answers"][-1]
    return {"question": a["question"], "topic": a["topic"], **a["grade"]}


def feedback_text(entry: dict) -> str:
    g = entry["grade"]
    if g.get("overall") is None:
        return "I couldn't grade that answer (the judge model failed). Moving on."
    lines = [f"Score: {g['overall']}/5 (correctness {g['correctness']}, depth {g['depth']}, "
             f"clarity {g['clarity']}, structure {g['structure']})"]
    if g.get("strengths"):
        lines.append("Good: " + "; ".join(g["strengths"][:2]))
    if g.get("improvements"):
        lines.append("Improve: " + "; ".join(g["improvements"][:2]))
    if g.get("model_answer"):
        lines.append(f"Model answer: {g['model_answer']}")
    return "\n".join(lines)


def after_grade(state: PilotState) -> str:
    return "summarise" if state["interview_session"].get("done") else "ask"


def after_ask(state: PilotState) -> str:
    return "summarise" if state["interview_session"].get("done") else "grade"


# ---------- report ----------

def build_summary(answers: list[dict], previous: list[dict]) -> dict:
    """Per-topic and overall averages, strengths, what to revise, and the change vs the last session."""
    graded = [a for a in answers if a["grade"].get("overall") is not None]
    by_topic: dict[str, list[float]] = defaultdict(list)
    for a in graded:
        by_topic[a["topic"]].append(a["grade"]["overall"])
    topic_avg = {t: round(sum(v) / len(v), 2) for t, v in by_topic.items()}
    average = round(sum(a["grade"]["overall"] for a in graded) / len(graded), 2) if graded else None
    prev = [p["summary"]["average"] for p in previous if (p.get("summary") or {}).get("average") is not None]
    improvements = [i for a in graded for i in a["grade"].get("improvements", [])[:1]]
    return {"average": average, "answered": len(graded), "asked": len(answers), "topic_averages": topic_avg,
            "strengths": [t for t, v in topic_avg.items() if v >= 4],
            "revise": [t for t, v in sorted(topic_avg.items(), key=lambda kv: kv[1]) if v < 3],
            "improvements": improvements[:5],
            "previous_average": prev[-1] if prev else None,
            "change": round(average - prev[-1], 2) if prev and average is not None else None}


def summary_text(s: dict, summary: dict) -> str:
    if summary["average"] is None:
        return "Interview ended before any answer was graded. Start again whenever you're ready."
    topics = ", ".join(f"{t} {v}/5" for t, v in summary["topic_averages"].items())
    text = [f"Interview report ({s['company']}, {s['round']} round): average {summary['average']}/5 "
            f"over {summary['answered']} answer(s).", f"By topic: {topics}."]
    if summary["strengths"]:
        text.append("Strong: " + ", ".join(summary["strengths"]) + ".")
    if summary["revise"]:
        text.append("Revise: " + ", ".join(summary["revise"]) + ".")
    if summary["improvements"]:
        text.append("Top fixes:\n" + "\n".join(f"- {i}" for i in summary["improvements"]))
    if summary["change"] is not None:
        trend = "up" if summary["change"] > 0 else "down" if summary["change"] < 0 else "flat"
        text.append(f"Compared with your last session ({summary['previous_average']}/5): {trend} {abs(summary['change'])}.")
    return "\n".join(text)


def summarise_node(state: PilotState) -> dict:
    s = state["interview_session"]
    user_id = state.get("user_id", "demo")
    try:
        previous = [p for p in crud.list_interviews(user_id) if p["id"] != s.get("session_id")]
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not load previous sessions: %s", exc)
        previous = []
    summary = build_summary(s["answers"], previous)
    if s.get("session_id"):
        try:
            crud.finish_interview(s["session_id"], summary)
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not close session: %s", exc)
    # After the last question its feedback has not been shown yet; after "stop" it already was.
    fresh = s["answers"] and s["index"] >= len(s["questions"])
    return {"interview_session": {**s, "summary": summary, "done": True},
            "messages": [AIMessage(content=summary_text(s, summary), name="interview",
                                   additional_kwargs={"interview_summary": summary,
                                                      # the last answer's feedback never reached an ask payload
                                                      "last_feedback": feedback_text(s["answers"][-1]) if fresh else None,
                                                      "last_grade": last_grade(s) if fresh else None})]}


def build_interview_graph(grader=None):
    """Compile the subgraph. It is added to the main graph as a single node named "interview"."""
    g = StateGraph(PilotState)
    g.add_node("prepare", prepare_node)
    g.add_node("ask", ask_node)
    g.add_node("grade", lambda state: grade_node(state, grader))
    g.add_node("summarise", summarise_node)
    g.add_edge(START, "prepare")
    g.add_edge("prepare", "ask")
    g.add_conditional_edges("ask", after_ask, ["grade", "summarise"])
    g.add_conditional_edges("grade", after_grade, ["ask", "summarise"])
    g.add_edge("summarise", END)
    return g.compile()
