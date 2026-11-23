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

import random
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.core.guard import grader_attempt
from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.roles import LABELS, role_family, role_in_text, same_family
from app.core.schemas import InterviewQuestion
from app.db import crud
from app.graph.context import last_human
from app.graph.state import PilotState
from app.rag.chains import detect_company
from app.rag.retriever import get_retriever
from app.tools import interview_tools
from app.tools.rag_tools import company_questions, split_questions

log = get_logger(__name__)

DEFAULT_N, MAX_N = 5, 10
STOP_WORDS = re.compile(r"^\s*(stop|end|quit|exit|end interview|stop interview)\s*[.!]?\s*$", re.I)
ROUND_WORDS: list[tuple[str, str]] = [
    (r"\bhr\b|behaviou?ral", "hr"), (r"managerial|manager", "managerial"),
    (r"\b(oa|online assessment|online test)\b", "oa"), (r"\bcoding\b|\bdsa\b", "coding"),
    (r"aptitude", "aptitude"), (r"technical|tech\b", "technical"),
]
# Stored rounds that count as the round the student picked. The retriever drops the round filter when it
# finds nothing, so without this check a coding session could get HR or aptitude questions.
ROUND_MATCH = {"technical": {"technical"}, "coding": {"coding"}, "hr": {"hr", "communication"},
               "managerial": {"managerial"}, "oa": {"oa"}, "aptitude": {"aptitude"}}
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
    "coding": [("Find the length of the longest substring without repeating characters. Explain your approach "
                "and its complexity.", "sliding window"),
               ("Given an array, return the indices of two numbers that add up to a target. Can you do it in O(n)?",
                "hashing"),
               ("How would you detect a cycle in a linked list? Give the complexity.", "linked list"),
               ("Find the k-th largest element in an array. Compare a heap with quickselect.", "heaps"),
               ("Count the number of islands in a grid of 0s and 1s. Which traversal would you use?", "graphs")],
    "managerial": [("Tell me about a project where the plan changed midway. What did you do?", "adaptability"),
                   ("How do you prioritise when two deadlines clash?", "prioritisation"),
                   ("Describe a disagreement with a teammate and how it was resolved.", "teamwork"),
                   ("What would you do in your first 30 days in this team?", "ownership"),
                   ("Tell me about a mistake you made and what you learned from it.", "self-awareness")],
    "data": [("Write a SQL query to find the second highest salary in an employees table.", "sql"),
             ("What is the difference between INNER JOIN and LEFT JOIN? When would you use each?", "sql"),
             ("Mean or median: which would you report for skewed data like order values, and why?", "statistics"),
             ("How do you handle missing values in a dataset before analysis?", "data cleaning"),
             ("A key metric dropped 10% last week. How would you find out why?", "analytics case")],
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
    role = role_in_text(text) or next(iter(profile.get("target_roles") or []), None)
    return {"company": company or (targets[0] if targets else "General"), "round": round_, "mode": mode, "n": n,
            "role": role}


QUESTION_START = re.compile(r"^(what|why|how|when|which|explain|write|implement|design|difference|find|tell|describe|"
                            r"given|reverse|check|can|is|are|does|define|compare|print|count|detect|sort)\b", re.I)


ROUND_NOTE = re.compile(r"^(about |around |~)?[\d.]+\s*([–-]\s*[\d.]+\s*)?(minutes?|mins?|hours?|hrs?)\b", re.I)


# "Two medium LeetCode-style problems": says what kind of question came, not which one.
VAGUE_LEVEL = re.compile(r"\b(easy|medium|hard|leetcode|coding contest)\b", re.I)
VAGUE_NOUN = re.compile(r"\bproblems?\b", re.I)
VAGUE_SUMMARY = re.compile(r"^(mixed|general|basic|some|a few|standard|common|usual)\b.*\bquestions?\b", re.I)
PUZZLE_TAGS = {"puzzles", "math", "aptitude"}
HR_TAGS = {"behavioural", "projects"}
# Behavioural questions that write-ups often list inside a combined "Technical + HR" round.
HR_TEXT = re.compile(
    # Phrases only, so technical wording like "second highest salary" or "bit shifts" is not caught.
    r"tell me about yourself|introduce yourself|your strengths?|weakness|why (do you want to )?join"
    r"|why (this|our) company|why should we hire|relocat|night shifts?|rotational shifts?|five years|5 years"
    r"|salary expectation|expected (salary|ctc)|\bctc\b|hobbies|your family|family background|\bbond\b"
    r"|notice period|higher studies|teamwork|conflict with|leadership|career goals?", re.I)
BEHAVIOURAL_ONLY_TAGS = {"behavioural", "hr", "communication"}


def is_hr_question(q: dict) -> bool:
    """True for a behavioural question, judged by its tags first and its wording second."""
    tags = set(q.get("topic_tags") or [])
    if tags:
        return tags <= BEHAVIOURAL_ONLY_TAGS
    return bool(HR_TEXT.search(q.get("question", "")))


def names_hr(round_name: str) -> bool:
    """True when a round heading says it includes HR, e.g. "Technical + HR Interview"."""
    return bool(re.search(r"\bHR\b", round_name or ""))


def is_round_note(text: str) -> bool:
    """A summary of a round ("About 30 minutes: SQL joins, ...", "Two medium problems") rather than a question."""
    text = text.strip()
    vague = bool(VAGUE_LEVEL.search(text) and VAGUE_NOUN.search(text)) and not text.endswith("?")
    return bool(ROUND_NOTE.match(text)) or vague or bool(VAGUE_SUMMARY.match(text))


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
        if not 15 < len(text) < 220 or text.count(". ") > 1 or is_round_note(text) or key in seen:
            continue  # too short, or a round description rather than a question
        seen.add(key)
        topic = (q.get("topic_tags") or ["general"])[0]
        by_topic[topic].append({"question": text, "topic": topic, "source_url": q.get("source_url", ""),
                                "title": q.get("title", ""), "company": q.get("company", ""),
                                "generated": False})
    picked: list[dict] = []
    while len(picked) < n and any(by_topic.values()):
        for topic in list(by_topic):  # round-robin over topics
            if by_topic[topic] and len(picked) < n:
                picked.append(by_topic[topic].pop(0))
    return picked


def _try_invoke(llm, prompt: str):
    """One question from the LLM, or None if that call failed (the fallback pool fills the gap)."""
    try:
        return llm.invoke(prompt)
    except Exception as exc:  # noqa: BLE001
        log.warning("Question generation call failed: %s", exc)
        return None


def generate_questions(setup: dict, have: list[dict], count: int, llm=None, notes: list[str] | None = None) -> list[dict]:
    """Top up with LLM-written questions (prompt D5), each marked generated=True.

    `notes` are round summaries from real experiences ("SQL joins, Pandas, metrics"): not askable as they
    are, but they tell the model what such a round covers.
    """
    if count <= 0:
        return []
    out: list[dict] = []
    try:
        if llm is None:
            from app.core.llm import get_llm

            llm = get_llm("agent").with_structured_output(InterviewQuestion)
        lines = [q["question"] for q in have] + [f"(round summary) {n}" for n in notes or []]
        context = "\n".join(f"[{i}] {line}" for i, line in enumerate(lines, 1)) or "(no retrieved questions)"
        asked = ", ".join(q["topic"] for q in have) or "none"
        base = render_prompt("interview_agent", company=setup["company"], round=setup["round"], mode=setup["mode"],
                             role=setup.get("role") or "fresher software role", context=context, asked_topics=asked)
        prompts = [base + f"\n\nPRODUCE A QUESTION now (a new one, not in the context). This is question {i} of "
                   f"{count} written at the same time, so pick area {i} of {count} different areas for this round."
                   for i in range(1, count + 1)]
        # One call per question, all at once: the student waits for the slowest call, not the sum of them.
        with ThreadPoolExecutor(max_workers=min(count, 5)) as pool:
            results = list(pool.map(lambda pr: _try_invoke(llm, pr), prompts))
        seen_topics = {q["topic"].lower() for q in have}
        for q in results:
            if q is not None and q.topic.lower() not in seen_topics:
                seen_topics.add(q.topic.lower())
                out.append({"question": q.question, "topic": q.topic, "source_url": "", "title": "", "generated": True})
    except Exception as exc:  # noqa: BLE001
        log.warning("Question generation failed (%s); using the fallback pool.", exc)
    family = role_family(setup.get("role"))
    pool = FALLBACK_QUESTIONS["hr" if setup["mode"] == "hr" else "data" if family == "data" and setup["round"] != "managerial"
                              else setup["round"] if setup["round"] in ("coding", "managerial") else "technical"]
    asked = {q["question"] for q in have + out}
    for text, topic in pool:
        if len(out) >= count:
            break
        if text not in asked:
            out.append({"question": text, "topic": topic, "source_url": "", "title": "", "generated": True})
    return out[:count]


def in_round(items: list[dict], round_: str) -> list[dict]:
    """Only the items asked in the round the student picked."""
    allowed = ROUND_MATCH.get(round_, {round_})
    kept = [q for q in items if q.get("round") in allowed]
    if round_ in ("technical", "coding", "oa", "aptitude"):
        # Combined "Technical + HR" rounds are labelled technical; their HR questions don't belong here.
        kept = [q for q in kept if not is_hr_question(q)]
    return kept


def combined_hr_questions(company: str) -> list[dict]:
    """Behavioural questions the company asked inside rounds labelled technical but headed "... + HR"."""
    chunks = [c for c in get_retriever().chunks
              if c.metadata.get("doc_type") == "experience" and c.metadata.get("company") == company
              and c.metadata.get("round") not in ROUND_MATCH["hr"] and names_hr(c.metadata.get("round_name", ""))]
    return [q for c in chunks for q in split_questions(c) if is_hr_question(q)]


def role_questions(role: str, round_: str, skip_company: str, limit: int = 40) -> list[dict]:
    """Questions other companies asked in the same round for the same kind of role (e.g. Data Analyst).

    Used when the target company's experiences are for a different role. Filtering on the stored role
    metadata is exact, which a similarity search over "data analyst" would not guarantee.
    """
    chunks = [c for c in get_retriever().chunks
              if c.metadata.get("doc_type") == "experience" and c.metadata.get("round") in ROUND_MATCH.get(round_, {round_})
              and c.metadata.get("company") != skip_company and role_family(c.metadata.get("role")) == role_family(role)]
    random.shuffle(chunks)  # a different mix each session, instead of the same first files every time
    items = [q for c in chunks for q in in_round(split_questions(c), round_)
             # "Why TCS?" makes no sense in a CRED interview, and puzzles are company-specific habits
             if q["company"].lower() not in q["question"].lower()
             and not (q["topic_tags"] and set(q["topic_tags"]) <= PUZZLE_TAGS)][:limit]
    for q in items:  # say where it came from, since it is not the company the student picked
        q["title"] = f"{q['company']} · {q['role']}"
    return items


def round_notes(items: list[dict], limit: int = 4) -> list[str]:
    """Round summaries among retrieved items, used as context for generated questions."""
    return [q["question"] for q in items if is_round_note(q["question"])][:limit]


def gather_questions(setup: dict) -> tuple[list[dict], str, list[str]]:
    """Real questions for the session, filtered to the student's role, a note for the intro, and round summaries.

    Order: the company's own questions for this kind of role, then the same role at other companies (at most
    half the session, so the rest are written for this company and role). HR rounds skip the role filter
    because behavioural questions don't depend on the role.
    """
    company, role, n = setup["company"], setup.get("role"), setup["n"]
    items: list[dict] = []
    if company != "General":
        try:
            items = in_round(company_questions(company, setup["round"], k=10)["questions"], setup["round"])
        except Exception as exc:  # noqa: BLE001
            log.warning("Question retrieval failed: %s", exc)
    if setup["round"] == "hr":
        # Write-ups often file technical questions under "HR"; keep the behavioural and project ones.
        items = [q for q in items if not q.get("topic_tags") or set(q["topic_tags"]) & HR_TAGS]
        if company != "General":
            try:
                seen = {q["question"] for q in items}
                items += [q for q in combined_hr_questions(company) if q["question"] not in seen]
            except Exception as exc:  # noqa: BLE001
                log.warning("Combined-round HR lookup failed: %s", exc)
    if setup["round"] == "hr" or role_family(role) is None:
        return pick_questions(items, n), "", round_notes(items)
    matching = [q for q in items if same_family(q.get("role"), role)]
    questions = pick_questions(matching, n)
    note = ""
    if items and not matching:
        other = sorted({LABELS[role_family(q.get("role")) or "software"] for q in items})
        note = (f"{company}'s interview experiences in the knowledge base are for {', '.join(other)} roles, "
                f"not {role}, so I left those out.")
    notes = round_notes(matching)
    if len(questions) < n:
        try:
            others = role_questions(role, setup["round"], company)
        except Exception as exc:  # noqa: BLE001
            log.warning("Role question lookup failed: %s", exc)
            others = []
        extra = pick_questions(others, min(n - len(questions), max(1, n // 2)))
        questions += extra
        notes += round_notes(others)
    return questions, note.strip(), notes[:4]


def source_text(own: int, borrowed: int, practice: int, setup: dict) -> str:
    """Where the questions came from, in words ("2 asked at TCS, 1 practice question")."""
    parts = []
    if own:
        parts.append(f"{own} asked at {setup['company']}")
    if borrowed:
        parts.append(f"{borrowed} asked to {setup.get('role') or 'candidates'} at other companies")
    if practice:
        parts.append(f"{practice} practice question{'s' if practice > 1 else ''} written for this round")
    return ", ".join(parts) or "none found"


def prepare_node(state: PilotState) -> dict:
    """Start a session: parse the request, fetch questions, open a DB record."""
    _, request = last_human(state.get("messages", []))
    setup = parse_request(request, state.get("user_profile") or {}, get_retriever().companies)
    questions, note, notes = gather_questions(setup)
    questions += generate_questions(setup, questions, setup["n"] - len(questions), notes=notes)
    session_id = None
    try:
        session_id = crud.start_interview(state.get("user_id", "demo"), setup["company"], setup["round"], setup["mode"])
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not record interview session: %s", exc)
    own = sum(not q["generated"] and (q.get("company") or setup["company"]) == setup["company"] for q in questions)
    borrowed = sum(not q["generated"] for q in questions) - own
    role = f" for {setup['role']}" if setup.get("role") else ""
    kind = {"hr": "an HR", "technical": "a technical", "company_specific": "a company-specific"}[setup["mode"]]
    intro = (f"Starting {kind} mock interview: {setup['company']}{role}, {setup['round']} round, "
             f"{len(questions)} questions: {source_text(own, borrowed, len(questions) - own - borrowed, setup)}. "
             + (note + " " if note else "") + "Type 'stop' to end early.")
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
    if grader_attempt(answer):
        try:
            crud.add_guard_event(state.get("user_id", "demo"), "grader_injection", answer)
        except Exception as exc:  # noqa: BLE001
            log.warning("Could not record guard event: %s", exc)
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
