"""Retriever tests (Phase 3 acceptance). Offline: hash embeddings, reranker disabled."""

import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def no_reranker(monkeypatch):
    monkeypatch.setenv("RERANKER_MODEL", "none")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_company_filter_only_returns_that_company(retriever):
    res = retriever.search("reverse a linked list", {"company": "Globex"}, k=5)
    assert res.chunks and all(c.metadata["company"] == "Globex" for c in res.chunks)
    assert not res.fallback_used


def test_bm25_finds_exact_rare_term(retriever):
    ids = retriever.bm25_search("zygohistomorphic", {})
    assert ids and "zygohistomorphic" in retriever.by_id[ids[0]].text


def test_topic_and_round_filters(retriever):
    res = retriever.search("problems asked", {"topic": "dynamic programming", "round": "oa"}, k=5)
    assert res.chunks
    assert all("dynamic programming" in c.topic_tags and c.metadata["round"] == "oa" for c in res.chunks)


def test_unknown_company_falls_back_and_is_low_confidence(retriever):
    res = retriever.search("interview process", {"company": "Initech"}, k=3)
    assert res.fallback_used and res.low_confidence
    assert "company" not in res.filters_used


def test_round_filter_relaxed_before_company(retriever):
    res = retriever.search("questions", {"company": "Globex", "round": "hr"}, k=3)
    assert res.fallback_used and not res.low_confidence
    assert res.filters_used == {"company": "Globex"}


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid", "hybrid_rerank"])
def test_all_modes_return_results(retriever, mode):
    assert retriever.search("graph shortest path", {}, k=2, mode=mode).chunks


def test_low_confidence_when_rerank_score_below_threshold(retriever, monkeypatch):
    monkeypatch.setenv("RERANKER_MODEL", "fake")
    get_settings.cache_clear()
    import app.rag.reranker as rr

    monkeypatch.setattr(rr, "rerank_scores", lambda q, passages: [0.01] * len(passages))
    res = retriever.search("graphs", {"company": "Globex"}, k=2)
    assert res.low_confidence and res.chunks[0].rerank_score == 0.01


def test_wrong_topic_without_company_still_answers(retriever):
    # A topic the rewriter guessed but no chunk has: relax it instead of returning nothing.
    res = retriever.search("reverse a linked list", {"topic": "segment tree", "doc_type": "hr"}, k=3, relax_doc_type=True)
    assert res.chunks and res.fallback_used and not res.low_confidence
