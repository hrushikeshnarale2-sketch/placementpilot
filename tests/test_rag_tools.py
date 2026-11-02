import pytest

from app.tools import rag_tools


@pytest.fixture
def use_fixture_kb(retriever, monkeypatch):
    monkeypatch.setattr(rag_tools, "get_retriever", lambda: retriever)
    return retriever


def test_company_questions_split_bullets(use_fixture_kb):
    out = rag_tools.retrieve_company_questions.invoke({"company": "Acme Corp", "round": "technical"})
    qs = {q["question"]: q for q in out["questions"]}
    assert "Reverse a linked list" in qs and qs["Reverse a linked list"]["topic_tags"] == ["linked list"]
    assert all(q["company"] == "Acme Corp" and q["source_url"] for q in out["questions"])


def test_company_questions_unknown_company(use_fixture_kb):
    out = rag_tools.retrieve_company_questions.invoke({"company": "Initech"})
    assert out["questions"] == [] and out["low_confidence"]


def test_retrieve_jd(use_fixture_kb):
    out = rag_tools.retrieve_jd.invoke({"company": "Globex"})
    assert "sql" in out["jd_text"] and out["source_url"] == "https://example.com/globex-jd"
    assert "error" in rag_tools.retrieve_jd.invoke({"company": "Acme Corp"})


def test_rag_tool_failure(monkeypatch):
    def boom():
        raise RuntimeError("no index")

    monkeypatch.setattr(rag_tools, "get_retriever", boom)
    assert "error" in rag_tools.retrieve_company_questions.invoke({"company": "Acme"})
