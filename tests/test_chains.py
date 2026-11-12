"""Answer chain tests with a fake LLM (no API key needed)."""

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from app.core.config import get_settings
from app.rag import chains


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setenv("RERANKER_MODEL", "none")
    get_settings.cache_clear()
    monkeypatch.setattr(chains, "load_aliases", lambda: {"globex": "Globex", "acme": "Acme Corp", "initech": "Initech"})
    yield
    get_settings.cache_clear()


def _no_llm(*_a, **_k):
    raise RuntimeError("no key")


def test_rule_based_rewrite_when_llm_missing(retriever, monkeypatch):
    monkeypatch.setattr("app.core.llm.get_llm", _no_llm)
    rw = chains.rewrite_query("What does Globex ask?", retriever=retriever)
    assert rw.company == "Globex" and rw.query == "What does Globex ask?"


def test_answer_has_citations(retriever, monkeypatch):
    calls = iter([RuntimeError, FakeListChatModel(responses=["Globex asks Dijkstra in the OA [1]."])])

    def fake_get_llm(purpose="agent", temperature=None):
        item = next(calls)
        if item is RuntimeError:
            raise RuntimeError("no rewrite model")
        return item

    monkeypatch.setattr("app.core.llm.get_llm", fake_get_llm)
    out = chains.answer_with_citations("What does Globex ask in the online test?", retriever=retriever)
    assert "[1]" in out["answer"]
    assert out["citations"] and out["citations"][0]["n"] == 1
    assert not out["low_confidence"]


def test_unknown_company_is_low_confidence(retriever, monkeypatch):
    def fake_get_llm(purpose="agent", temperature=None):
        if purpose == "cheap":
            raise RuntimeError("no rewrite model")
        return FakeListChatModel(responses=[chains.NOT_ENOUGH_DATA])

    monkeypatch.setattr("app.core.llm.get_llm", fake_get_llm)
    monkeypatch.setattr(chains, "detect_company", lambda text, known: "Initech")
    out = chains.answer_with_citations("What is Initech's process?", retriever=retriever)
    assert out["low_confidence"] and out["citations"] == []


def test_general_question_uses_placementpilot_prompt(retriever, monkeypatch):
    """No company + nothing relevant -> general prompt that knows PlacementPilot, no 'not enough data'."""
    prompts = []

    class Spy(FakeListChatModel):
        def invoke(self, prompt, *a, **k):  # type: ignore[override]
            prompts.append(str(prompt))
            return super().invoke(prompt, *a, **k)

    def fake_get_llm(purpose="agent", temperature=None):
        if purpose == "cheap":
            raise RuntimeError("no rewrite model")
        return Spy(responses=["Start with PlacementPilot's Resume Analyzer."])

    monkeypatch.setattr("app.core.llm.get_llm", fake_get_llm)
    monkeypatch.setattr(chains, "detect_company", lambda text, known: None)
    monkeypatch.setattr(retriever, "search", lambda *a, **k: chains.SearchResult(chunks=[], low_confidence=True))
    out = chains.answer_with_citations("Which is the best platform to prepare for placements?", retriever=retriever)
    assert out["general"] and out["citations"] == []
    assert "Mock Interview Coach" in prompts[0] and "numbered context" not in prompts[0]


def test_company_question_without_data_keeps_rag_prompt(retriever, monkeypatch):
    prompts = []

    def fake_get_llm(purpose="agent", temperature=None):
        if purpose == "cheap":
            raise RuntimeError("no rewrite model")
        model = FakeListChatModel(responses=[chains.NOT_ENOUGH_DATA])
        orig = model.invoke
        object.__setattr__(model, "invoke", lambda p, *a, **k: (prompts.append(str(p)), orig(p, *a, **k))[1])
        return model

    monkeypatch.setattr("app.core.llm.get_llm", fake_get_llm)
    monkeypatch.setattr(chains, "detect_company", lambda text, known: "Initech")
    out = chains.answer_with_citations("What is Initech's process?", retriever=retriever)
    assert not out["general"] and "numbered context" in prompts[0]
