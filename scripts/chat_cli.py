"""Chat with PlacementPilot in the terminal (handles plan approval and interview pauses).

    python scripts/chat_cli.py --user demo            # thread = user id, remembered across runs
    python scripts/chat_cli.py --user demo --new      # start a fresh thread
    python scripts/chat_cli.py --user demo --verbose  # also log time per agent step
"""

import argparse
import json
import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402
from langgraph.types import Command  # noqa: E402

from app.core.logging import setup_logging  # noqa: E402
from app.db import crud  # noqa: E402
from app.graph.builder import build_graph  # noqa: E402
from app.rag.reranker import rerank_scores, reranker_enabled  # noqa: E402
from app.rag.retriever import get_retriever  # noqa: E402


def warm_up() -> None:
    """Load the embedding and reranker models now, so the first question isn't slow."""
    out("Loading models (first start only takes a while)...")
    get_retriever().embedder.embed_query("warm up")
    if reranker_enabled():
        rerank_scores("warm up", ["warm up"])


def out(text: str = "") -> None:
    sys.stdout.write(text + "\n")


def show_new_messages(values: dict, seen: int) -> int:
    """Print agent replies added since the last print; return the new message count."""
    messages = values.get("messages", [])
    for m in messages[seen:]:
        if isinstance(m, AIMessage) and m.content:
            if m.name == "interview" and "interview_summary" not in m.additional_kwargs:
                continue  # already shown live with each question
            tools = m.additional_kwargs.get("tools_called")
            out(f"\n[{m.name or 'assistant'}]" + (f" (tools: {', '.join(tools)})" if tools else ""))
            out(str(m.content))
    return len(messages)


def ask_interrupt(payload: dict):
    """Turn an interrupt payload into the resume value."""
    if payload.get("type") == "plan_approval":
        s = payload["summary"]
        out(f"\n[planner] Proposed plan: {s['days']} days, {s['tasks']} tasks, {s['hours_per_day']} h/day.")
        out("Hours by type: " + json.dumps(s["hours_by_type"]))
        for t in payload["plan"][:6]:
            out(f"  {t['date']} {t['start_time'][:5]} {t['duration_min']:>3} min  {t['title']}")
        if payload.get("missing_reports"):
            out("Missing reports: " + ", ".join(payload["missing_reports"]))
        choice = input("approve / edit / reject > ").strip().lower()
        if choice.startswith("e"):
            return {"action": "edit", "instructions": input("What should change? > ")}
        return {"action": "approve" if choice.startswith("a") else "reject"}
    if payload.get("type") == "interview_question":
        for extra in (payload.get("feedback"), payload.get("intro")):
            if extra:
                out(f"\n[interview] {extra}")
        tag = " (generated)" if payload.get("generated") else ""
        out(f"\n[interview] Q{payload['index']}/{payload['total']} [{payload['topic']}]{tag}: {payload['question']}")
        return input("your answer > ")
    return input(f"{payload} > ")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--user", default="demo")
    p.add_argument("--new", action="store_true", help="start a new conversation thread")
    p.add_argument("--verbose", action="store_true", help="log how long each agent step takes")
    a = p.parse_args()
    if a.verbose:
        setup_logging()
        logging.getLogger("groq").setLevel(logging.WARNING)
    warm_up()
    graph = build_graph()
    thread = f"{a.user}:{uuid.uuid4().hex[:6]}" if a.new else a.user
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 60}
    profile = crud.get_profile(a.user) or {}
    seen = len(graph.get_state(config).values.get("messages", []))
    out(f"PlacementPilot chat (user {a.user}, thread {thread}). Ctrl+C to quit.")
    while True:
        text = input("\nyou > ").strip()
        if not text:
            continue
        inputs = {"messages": [HumanMessage(text)], "user_id": a.user, "user_profile": profile}
        start = time.perf_counter()
        result = graph.invoke(inputs, config)
        while True:
            seen = show_new_messages(result, seen)
            out(f"({time.perf_counter() - start:.1f}s)")
            pending = result.get("__interrupt__")
            if not pending:
                break
            value = ask_interrupt(pending[0].value)
            start = time.perf_counter()
            result = graph.invoke(Command(resume=value), config)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        out("\nBye.")
