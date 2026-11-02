"""fetch_leetcode_stats tool (Part A9 #5).

LeetCode has no official public API; this uses the GraphQL endpoint its own website
calls. It can change or rate-limit without notice, so we send browser-like headers,
cache results for 6 hours, and return a clear error instead of failing.
"""

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.cache import cached
from app.core.topics import map_tag_counts
from app.tools.common import HTTPError, request_json, tool_error

URL = "https://leetcode.com/graphql"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://leetcode.com",
    "Content-Type": "application/json",
}
QUERY = """
query userStats($username: String!) {
  matchedUser(username: $username) {
    submitStatsGlobal { acSubmissionNum { difficulty count } }
    tagProblemCounts {
      advanced { tagName problemsSolved }
      intermediate { tagName problemsSolved }
      fundamental { tagName problemsSolved }
    }
  }
}
"""


def parse_stats(data: dict) -> dict | None:
    """Convert the GraphQL response into {solved, by_tag, by_topic}; None if the user doesn't exist."""
    user = (data.get("data") or {}).get("matchedUser")
    if not user:
        return None
    solved = {"easy": 0, "medium": 0, "hard": 0, "total": 0}
    for row in user["submitStatsGlobal"]["acSubmissionNum"]:
        key = row["difficulty"].lower()
        solved["total" if key == "all" else key] = row["count"]
    by_tag: dict[str, int] = {}
    for level in ("fundamental", "intermediate", "advanced"):
        for row in user["tagProblemCounts"].get(level) or []:
            by_tag[row["tagName"]] = by_tag.get(row["tagName"], 0) + row["problemsSolved"]
    return {"solved": solved, "by_tag": by_tag, "by_topic": map_tag_counts(by_tag, "leetcode")}


@cached()
def fetch_stats(username: str) -> dict:
    """Call LeetCode (cached 6 h). Error dicts are not cached."""
    try:
        data = request_json("POST", URL, headers=HEADERS, json={"query": QUERY, "variables": {"username": username}})
    except HTTPError as exc:
        return tool_error(f"LeetCode returned {exc.status}.",
                          "LeetCode may be rate-limiting; try again in a few minutes or tell me your solved counts.")
    stats = parse_stats(data)
    if stats is None:
        return tool_error(f"LeetCode user '{username}' not found.", "Check the username on your LeetCode profile URL.")
    return {"username": username, **stats}


class LeetCodeArgs(BaseModel):
    username: str = Field(description="LeetCode username")


@tool("fetch_leetcode_stats", args_schema=LeetCodeArgs)
def fetch_leetcode_stats(username: str) -> dict:
    """Get a student's LeetCode solved counts by difficulty and per topic tag
    ({solved: {easy, medium, hard, total}, by_tag, by_topic}). by_topic uses canonical topic names."""
    username = username.strip().rstrip("/").split("/")[-1]
    if not username:
        return tool_error("Empty LeetCode username.", "Ask the student for their LeetCode username.")
    try:
        return fetch_stats(username)
    except Exception as exc:  # noqa: BLE001 - network down, JSON changed, ...
        return tool_error(f"Could not reach LeetCode: {exc}", "Check the internet connection, or share solved counts manually.")
