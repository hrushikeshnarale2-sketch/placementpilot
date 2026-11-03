"""Coding agent node (prompt D3): LeetCode/Codeforces stats -> weak topics for the target company."""

from app.core.prompts import render_prompt
from app.graph.agents.base import run_tool_agent
from app.graph.agents.persist import save_report
from app.graph.context import profile_text
from app.graph.state import PilotState
from app.tools import CODING_TOOLS


def coding_node(state: PilotState, model=None) -> dict:
    prompt = render_prompt("coding_agent", profile=profile_text(state.get("user_profile")))
    reply, outputs, called = run_tool_agent("coding", prompt, CODING_TOOLS, state.get("messages", []), model)
    update: dict = {"messages": [reply]}
    if "compute_weak_topics" in outputs:
        update["coding_report"] = outputs["compute_weak_topics"]
        save_report(state, "coding", outputs["compute_weak_topics"])
    reply.additional_kwargs["tools_called"] = called
    return update
