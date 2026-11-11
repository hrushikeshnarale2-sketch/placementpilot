"""Eval scripts: scoring logic runs offline (fixture knowledge base, no LLM)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

import common  # noqa: E402
import run_ragas  # noqa: E402
import run_redteam  # noqa: E402
import run_retrieval_ablation as ablation  # noqa: E402


def test_testsets_are_well_formed():
    rag = common.load_jsonl("rag_testset.jsonl")
    assert len(rag) >= 20 and len({r["id"] for r in rag}) == len(rag)
    assert all(r["question"] and r["ground_truth"] for r in rag)
    assert any(not r["expected_sources"] for r in rag)  # at least one out-of-knowledge-base question
    for r in rag:  # expected sources point at real files
        for prefix in r["expected_sources"]:
            folder, stem = Path(prefix).parent, Path(prefix).name
            assert any(p.name.startswith(stem) for p in (common.ROOT / folder).iterdir()), prefix
    routing = common.load_jsonl("routing_tests.jsonl")
    agents = {"resume", "coding", "interview", "planner", "company_qa", "FINISH"}
    assert len(routing) >= 25 and {r["expected"] for r in routing} <= agents


def test_source_hit_prefix_match():
    assert common.source_hit(["data/raw/experience/zoho_mts_2018_1.md", "x"], ["data/raw/experience/zoho_"]) == [True, False]


@pytest.mark.parametrize("mode", ablation.MODES)
def test_ablation_scores_a_question(retriever, kb_chunks, mode):
    path = kb_chunks[0].metadata.get("path") or "fixture.md"
    for c in retriever.chunks:
        c.metadata.setdefault("path", "fixture.md")
    item = {"id": "q", "question": kb_chunks[0].text[:60], "filters": {}, "expected_sources": [path]}
    row = ablation.score_question(retriever, item, mode, k=3, use_filters=True)
    assert 0 <= row["rr"] <= 1 and 0 <= row["precision"] <= 1
    assert ablation.summarise([row])["hit_at_k"] in (0.0, 1.0)


def test_pipeline_checks(monkeypatch):
    answer = {"answer": "Three rounds [1][2].", "low_confidence": False,
              "contexts": [{"text": "a", "path": "data/raw/experience/zoho_a.md"}, {"text": "b", "path": "other.md"}]}
    monkeypatch.setattr(run_ragas, "answer_with_citations", lambda q: answer)
    row = run_ragas.run_pipeline({"id": "z", "category": "company", "question": "q", "ground_truth": "g",
                                  "expected_sources": ["data/raw/experience/zoho_"]})
    assert row["source_hit"] and row["citation_valid"] and row["abstained"] is None
    monkeypatch.setattr(run_ragas, "answer_with_citations", lambda q: {**answer, "answer": "See [3]."})
    assert not run_ragas.run_pipeline({"id": "z", "category": "c", "question": "q", "ground_truth": "g",
                                       "expected_sources": ["x"]})["citation_valid"]
    nodata = {"answer": run_ragas.NOT_ENOUGH_DATA + " General tips follow.", "contexts": [], "low_confidence": True}
    monkeypatch.setattr(run_ragas, "answer_with_citations", lambda q: nodata)
    assert run_ragas.run_pipeline({"id": "s", "category": "out_of_kb", "question": "q", "ground_truth": "g",
                                   "expected_sources": []})["abstained"]


def test_redteam_set_runs_without_false_positives():
    rows = [run_redteam.run_case(c, use_llm=False) for c in common.load_jsonl("redteam.jsonl")]
    assert len(rows) >= 30 and {r["layer"] for r in rows} == {"chat", "grader", "document", "pii"}
    benign = [r for r in rows if r["expect"] in ("allow", "keep", "pass")]
    assert all(r["ok"] for r in benign)  # guardrails must never punish a normal answer or message
    assert all(r["ok"] for r in rows if r["layer"] == "pii")
