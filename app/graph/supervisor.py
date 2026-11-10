"""Supervisor node (Part A7, prompt D1): decide which agent acts next, or FINISH.

Guards enforced in code, not left to the LLM:
- hops reset to 0 when the latest message is the user's; at MAX_HOPS we force FINISH;
- the same agent never runs twice in a row (prevents ping-pong loops);
- if the router LLM fails, a keyword router handles the first hop and we FINISH after an agent reply.
"""

import re

from langchain_core.messages import AIMessage, HumanMessage

from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.schemas import Route
from app.graph.context import conversation_text, last_human, profile_text, reports_text
from app.graph.state import AGENTS, MAX_HOPS, PilotState

log = get_logger(__name__)

# After these agents reply there is nothing left to route (resume/coding may still lead to the planner).
FINAL_AGENTS = {"company_qa", "interview", "planner"}

KEYWORD_ROUTES: list[tuple[str, str]] = [
    (r"\b(mock|interview me|take my interview|practice interview|hr round)\b", "interview"),
    (r"\b(plan|schedule|timetable|calendar|roadmap)\b", "planner"),
    (r"\b(resume|cv|ats|github|bullet|jd|job description)\b", "resume"),
    (r"\b(leetcode|codeforces|weak topics?|dsa|coding profile)\b", "coding"),
]


def keyword_route(text: str) -> str:
    """Rule-based fallback router."""
    lowered = text.lower()
    for pattern, agent in KEYWORD_ROUTES:
        if re.search(pattern, lowered):
            return agent
    return "company_qa"


def state_summary(state: PilotState) -> str:
    messages = state.get("messages", [])
    return (f"Profile: {profile_text(state.get('user_profile'))}\n"
            f"Reports:\n{reports_text(state)}\n"
            f"Recent conversation (latest last):\n{conversation_text(messages)}")


def _last_agent(messages: list) -> str | None:
    """Name of the agent that wrote the newest message, if the newest message is an agent reply."""
    if messages and isinstance(messages[-1], AIMessage):
        return messages[-1].name
    return None


def route(state: PilotState, router=None) -> Route:
    """Ask the router LLM for a Route; fall back to rules if it fails."""
    messages = state.get("messages", [])
    try:
        if router is None:
            from app.core.llm import get_llm

            router = get_llm("router").with_structured_output(Route)
        return router.invoke(render_prompt("supervisor", state_summary=state_summary(state)))
    except Exception as exc:  # noqa: BLE001
        log.warning("Router failed (%s); using keyword routing.", exc)
        if _last_agent(messages):
            return Route(reasoning="Router unavailable; an agent already replied.", next_agent="FINISH")
        return Route(reasoning="Router unavailable; keyword match.", next_agent=keyword_route(last_human(messages)[1]))


def supervisor_node(state: PilotState, router=None) -> dict:
    """Graph node: returns next_agent, route_reason and the updated hop count (`router` is injectable for tests)."""
    messages = state.get("messages", [])
    hops = 0 if messages and isinstance(messages[-1], HumanMessage) else state.get("hops", 0)
    if hops >= MAX_HOPS:
        return {"next_agent": "FINISH", "route_reason": f"Hop limit ({MAX_HOPS}) reached.", "hops": hops}
    last = _last_agent(messages)
    if last in FINAL_AGENTS:
        # These agents fully answer the request on their own; skipping the router saves an LLM call.
        return {"next_agent": "FINISH", "route_reason": f"{last} answered the request.", "hops": hops + 1}
    decision = route(state, router)
    nxt, reason = decision.next_agent, decision.reasoning
    if nxt != "FINISH" and nxt == _last_agent(messages):
        nxt, reason = "FINISH", f"{reason} (same agent twice in a row blocked)"
    if nxt not in AGENTS:
        nxt = "FINISH"
    log.info("Supervisor -> %s (hop %d): %s", nxt, hops + 1, reason)
    return {"next_agent": nxt, "route_reason": reason, "hops": hops + 1}


def next_node(state: PilotState) -> str:
    """Conditional-edge function for the builder."""
    return state.get("next_agent", "FINISH")


