"""fetch_codeforces_stats tool (Part A9 #6) using the official Codeforces API."""

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.cache import cached
from app.core.topics import map_tag_counts
from app.tools.common import HTTPError, request_json, tool_error

API = "https://codeforces.com/api"


def summarise(info: dict, submissions: list[dict]) -> dict:
    """Unique accepted problems keyed by (contestId, index), with tag counts."""
    solved: dict[tuple, list[str]] = {}
    for sub in submissions:
        if sub.get("verdict") != "OK":
            continue
        p = sub.get("problem", {})
        key = (p.get("contestId") or p.get("problemsetName"), p.get("index"))
        solved[key] = p.get("tags", [])
    by_tag: dict[str, int] = {}
    for tags in solved.values():
        for t in tags:
            by_tag[t] = by_tag.get(t, 0) + 1
    return {
        "handle": info.get("handle"), "rating": info.get("rating"), "max_rating": info.get("maxRating"),
        "rank": info.get("rank"), "max_rank": info.get("maxRank"), "total_solved": len(solved),
        "by_tag": by_tag, "by_topic": map_tag_counts(by_tag, "codeforces"),
    }


@cached()
def fetch_stats(handle: str) -> dict:
    """Call user.info and user.status (cached 6 h)."""
    try:
        info = request_json("GET", f"{API}/user.info", params={"handles": handle})
        status = request_json("GET", f"{API}/user.status", params={"handle": handle})
    except HTTPError as exc:
        if exc.status == 400:
            return tool_error(f"Codeforces handle '{handle}' not found.", "Check the handle on your Codeforces profile.")
        return tool_error(f"Codeforces returned {exc.status}.", "Try again in a minute.")
    if info.get("status") != "OK" or status.get("status") != "OK":
        return tool_error(f"Codeforces error: {info.get('comment') or status.get('comment')}", "Check the handle.")
    return summarise(info["result"][0], status["result"])


class CodeforcesArgs(BaseModel):
    handle: str = Field(description="Codeforces handle")


@tool("fetch_codeforces_stats", args_schema=CodeforcesArgs)
def fetch_codeforces_stats(handle: str) -> dict:
    """Get a student's Codeforces rating, max rank and unique solved problems per tag
    ({rating, max_rating, rank, max_rank, total_solved, by_tag, by_topic})."""
    handle = handle.strip().rstrip("/").split("/")[-1]
    if not handle:
        return tool_error("Empty Codeforces handle.", "Ask the student for their handle.")
    try:
        return fetch_stats(handle)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Could not reach Codeforces: {exc}", "Check the internet connection and try again.")
