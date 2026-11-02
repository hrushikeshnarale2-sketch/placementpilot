import httpx
import respx

from app.tools.codeforces_tool import fetch_codeforces_stats
from app.tools.leetcode_tool import URL, fetch_leetcode_stats

LC_OK = {"data": {"matchedUser": {
    "submitStatsGlobal": {"acSubmissionNum": [{"difficulty": "All", "count": 120}, {"difficulty": "Easy", "count": 70},
                                              {"difficulty": "Medium", "count": 45}, {"difficulty": "Hard", "count": 5}]},
    "tagProblemCounts": {"fundamental": [{"tagName": "Array", "problemsSolved": 60}, {"tagName": "String", "problemsSolved": 20}],
                         "intermediate": [{"tagName": "Hash Table", "problemsSolved": 25},
                                          {"tagName": "Dynamic Programming", "problemsSolved": 4}],
                         "advanced": []}}}}


@respx.mock
def test_leetcode_success():
    route = respx.post(URL).mock(return_value=httpx.Response(200, json=LC_OK))
    out = fetch_leetcode_stats.invoke({"username": "asha"})
    assert out["solved"] == {"easy": 70, "medium": 45, "hard": 5, "total": 120}
    assert out["by_topic"]["arrays"] == 60 and out["by_topic"]["dynamic programming"] == 4
    assert route.calls[0].request.headers["Referer"] == "https://leetcode.com"
    fetch_leetcode_stats.invoke({"username": "asha"})
    assert route.call_count == 1  # second call served from cache


@respx.mock
def test_leetcode_user_not_found():
    respx.post(URL).mock(return_value=httpx.Response(200, json={"data": {"matchedUser": None}}))
    assert "not found" in fetch_leetcode_stats.invoke({"username": "ghost"})["error"]


@respx.mock
def test_leetcode_blocked():
    respx.post(URL).mock(return_value=httpx.Response(403))
    out = fetch_leetcode_stats.invoke({"username": "asha"})
    assert "403" in out["error"] and out["hint"]


@respx.mock
def test_leetcode_network_error():
    respx.post(URL).mock(side_effect=httpx.ConnectError("down"))
    assert "error" in fetch_leetcode_stats.invoke({"username": "asha"})


CF = "https://codeforces.com/api"


@respx.mock
def test_codeforces_success_counts_unique_problems():
    respx.get(f"{CF}/user.info").mock(return_value=httpx.Response(200, json={"status": "OK", "result": [
        {"handle": "asha", "rating": 1400, "maxRating": 1500, "rank": "specialist", "maxRank": "specialist"}]}))
    subs = [
        {"verdict": "OK", "problem": {"contestId": 1, "index": "A", "tags": ["greedy", "math"]}},
        {"verdict": "OK", "problem": {"contestId": 1, "index": "A", "tags": ["greedy", "math"]}},  # duplicate AC
        {"verdict": "WRONG_ANSWER", "problem": {"contestId": 2, "index": "B", "tags": ["dp"]}},
        {"verdict": "OK", "problem": {"contestId": 3, "index": "C", "tags": ["dp"]}},
    ]
    respx.get(f"{CF}/user.status").mock(return_value=httpx.Response(200, json={"status": "OK", "result": subs}))
    out = fetch_codeforces_stats.invoke({"handle": "asha"})
    assert out["total_solved"] == 2 and out["by_tag"] == {"greedy": 1, "math": 1, "dp": 1}
    assert out["rating"] == 1400 and out["by_topic"]["dynamic programming"] == 1


@respx.mock
def test_codeforces_bad_handle():
    respx.get(f"{CF}/user.info").mock(return_value=httpx.Response(400, json={"status": "FAILED"}))
    assert "not found" in fetch_codeforces_stats.invoke({"handle": "zz"})["error"]


def test_codeforces_empty_handle():
    assert "error" in fetch_codeforces_stats.invoke({"handle": ""})
