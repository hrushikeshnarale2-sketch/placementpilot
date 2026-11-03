"""Helpers that turn graph state into prompt text, and read results out of agent runs."""

import json
from datetime import date

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

REPORT_KEYS = ("ats_report", "github_report", "coding_report", "study_plan")


def last_human(messages: list[BaseMessage]) -> tuple[int, str]:
    """(index, text) of the latest human message; (-1, "") if none."""
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], HumanMessage):
            return i, str(messages[i].content)
    return -1, ""


def profile_text(profile: dict | None) -> str:
    """Compact profile for prompts, including days left until placement."""
    if not profile:
        return "No profile yet (ask the student for target companies, role and placement date)."
    p = dict(profile)
    if p.get("placement_date"):
        try:
            p["days_until_placement"] = (date.fromisoformat(str(p["placement_date"])) - date.today()).days
        except ValueError:
            pass
    keep = ("name", "branch", "grad_year", "target_companies", "target_roles", "placement_date",
            "days_until_placement", "hours_per_day", "github_username", "leetcode_username", "codeforces_handle")
    return json.dumps({k: p[k] for k in keep if p.get(k) not in (None, "", [])}, default=str)


def reports_text(state: dict) -> str:
    """One line per report: present (with its headline numbers) or missing."""
    lines = []
    ats = state.get("ats_report")
    lines.append(f"ats_report: score {ats['score']}, missing {ats['missing_keywords'][:8]}" if ats else "ats_report: missing")
    gh = state.get("github_report")
    lines.append(f"github_report: top repos {[r['name'] for r in gh['recommended_repos']]}" if gh else "github_report: missing")
    cr = state.get("coding_report")
    lines.append(f"coding_report: weak topics {[w['topic'] for w in cr['weak_topics']]} for {cr.get('target_company')}"
                 if cr else "coding_report: missing")
    lines.append(f"study_plan: {len(state['study_plan'])} tasks" if state.get("study_plan") else "study_plan: missing")
    lines.append(f"resume file: {state['resume_path']}" if state.get("resume_path") else "resume file: none uploaded")
    return "\n".join(lines)


def conversation_text(messages: list[BaseMessage], n: int = 8) -> str:
    """Last n messages as 'speaker: text', with agent replies labelled by agent name."""
    out = []
    for m in messages[-n:]:
        if isinstance(m, HumanMessage):
            who = "user"
        elif isinstance(m, AIMessage):
            who = f"agent:{m.name or 'assistant'}"
        else:
            continue
        out.append(f"{who}: {str(m.content)[:600]}")
    return "\n".join(out)


def tool_outputs(messages: list[BaseMessage]) -> dict[str, dict]:
    """Latest successful JSON output per tool name from an agent run."""
    found: dict[str, dict] = {}
    for m in messages:
        if isinstance(m, ToolMessage):
            try:
                data = json.loads(m.content) if isinstance(m.content, str) else m.content
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and "error" not in data:
                found[m.name or ""] = data
    return found


def final_reply(messages: list[BaseMessage], agent: str) -> AIMessage:
    """The agent's last text answer, re-tagged with the agent's name for the supervisor and UI."""
    for m in reversed(messages):
        if isinstance(m, AIMessage) and m.content and not m.tool_calls:
            return AIMessage(content=m.content, name=agent)
    return AIMessage(content="I couldn't complete that step. Please try again.", name=agent)
