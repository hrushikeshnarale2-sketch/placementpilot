"""compute_weak_topics tool: wraps app/core/weakness.py for the coding agent.

It fetches the stats and company questions itself (both are cached), so the agent
doesn't have to pass large JSON blobs through tool arguments.
"""

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.weakness import compute_weak_topics as compute
from app.tools import codeforces_tool, leetcode_tool
from app.tools.common import is_error, tool_error
from app.tools.rag_tools import company_questions


class WeakTopicArgs(BaseModel):
    company: str = Field(description="target company")
    leetcode_username: str | None = None
    codeforces_handle: str | None = None


@tool("compute_weak_topics", args_schema=WeakTopicArgs)
def compute_weak_topics(company: str, leetcode_username: str | None = None, codeforces_handle: str | None = None) -> dict:
    """Find the student's top 5 weak DSA topics for a target company:
    weakness = how often the company asks the topic x (1 - solved/30). Returns a CodingReport."""
    if not (leetcode_username or codeforces_handle):
        return tool_error("No coding profile given.", "Ask for a LeetCode username or Codeforces handle.")
    try:
        lc = leetcode_tool.fetch_stats(leetcode_username) if leetcode_username else None
        cf = codeforces_tool.fetch_stats(codeforces_handle) if codeforces_handle else None
        if all(s is None or is_error(s) for s in (lc, cf)):
            return tool_error("Could not fetch any coding stats.", (lc or cf or {}).get("hint", "Check the handles."))
        qs = company_questions(company, k=20)
        if not qs["questions"]:
            return tool_error(f"No interview data for {company}.", "Pick a company from the knowledge base.")
        report = compute(qs["questions"], lc if not is_error(lc) else None, cf if not is_error(cf) else None, company)
        return {**report.model_dump(), "questions_used": len(qs["questions"])}
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Weak-topic analysis failed: {exc}", "Try again in a minute.")
