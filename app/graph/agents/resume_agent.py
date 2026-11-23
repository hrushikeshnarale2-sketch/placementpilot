"""Resume agent node (prompt D2): parse, score against a JD, rewrite bullets, analyse GitHub."""

from app.core.prompts import render_prompt
from app.graph.agents.base import run_tool_agent
from app.graph.agents.persist import save_report
from app.graph.agents.quick_ats import quick_ats
from app.graph.context import profile_text, reports_text
from app.graph.state import PilotState
from app.tools import RESUME_TOOLS


def resume_node(state: PilotState, model=None) -> dict:
    action = state.get("action") or {}
    if action.get("kind") == "ats":
        return quick_ats(state, action)  # the Resume page's Score button: fixed pipeline, no tool-choosing loop
    reports = reports_text(state) + f"\nuser_id: {state.get('user_id', 'demo')}"
    prompt = render_prompt("resume_agent", profile=profile_text(state.get("user_profile")), reports=reports)
    reply, outputs, called = run_tool_agent("resume", prompt, RESUME_TOOLS, state.get("messages", []), model)
    update: dict = {"messages": [reply]}
    if "parse_resume" in outputs:
        update["resume_data"] = outputs["parse_resume"]
    if "ats_score" in outputs:
        ats = outputs["ats_score"]
        if "rewrite_bullets" in outputs:
            ats = {**ats, "rewritten_bullets": outputs["rewrite_bullets"].get("rewrites", [])}
        update["ats_report"] = ats
        save_report(state, "ats", ats)
    if "analyze_github" in outputs:
        update["github_report"] = outputs["analyze_github"]
        save_report(state, "github", outputs["analyze_github"])
    reply.additional_kwargs["tools_called"] = called
    return update
