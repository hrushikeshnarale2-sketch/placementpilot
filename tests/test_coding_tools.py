from app.tools import coding_tools


def test_weak_topics_tool(monkeypatch):
    monkeypatch.setattr(coding_tools.leetcode_tool, "fetch_stats", lambda u: {"by_topic": {"arrays": 2}})
    monkeypatch.setattr(coding_tools, "company_questions",
                        lambda company, k=20: {"questions": [{"topic_tags": ["arrays"]}, {"topic_tags": ["graphs"]}]})
    out = coding_tools.compute_weak_topics.invoke({"company": "Acme", "leetcode_username": "asha"})
    assert [w["topic"] for w in out["weak_topics"]] == ["graphs", "arrays"] and out["questions_used"] == 2


def test_weak_topics_tool_errors(monkeypatch):
    assert "error" in coding_tools.compute_weak_topics.invoke({"company": "Acme"})
    monkeypatch.setattr(coding_tools.leetcode_tool, "fetch_stats", lambda u: {"error": "blocked", "hint": "later"})
    out = coding_tools.compute_weak_topics.invoke({"company": "Acme", "leetcode_username": "asha"})
    assert out["hint"] == "later"
