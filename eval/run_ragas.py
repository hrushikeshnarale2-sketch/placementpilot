"""Answer quality for the RAG chain on eval/rag_testset.jsonl.

For each question the real pipeline runs (query rewrite -> hybrid retrieval -> cited answer). Then:

RAGAS metrics (LLM-as-judge, needs an LLM key):
    faithfulness        are the answer's claims supported by the retrieved passages?
    answer_relevancy    does the answer address the question?
    context_precision   are the relevant passages ranked near the top?
    context_recall      do the passages cover the reference answer?
Deterministic checks (no judge):
    source_hit          a passage from the expected file was used
    citation_valid      every [n] in the answer points to a real passage, and there is at least one
    abstained           the out-of-knowledge-base question got the "not enough data" answer

    python eval/run_ragas.py                 # all questions
    python eval/run_ragas.py --limit 5       # quick check
    python eval/run_ragas.py --no-ragas      # only the deterministic checks (fast, cheap)
Results: eval/results/ragas.json. Groq's free tier is rate limited, so RAGAS runs one call at a time.
"""

import argparse
import math
import sys
import time
import types

from common import load_jsonl, save_result, source_hit
from langchain_core.embeddings import Embeddings

from app.core.logging import get_logger
from app.rag.chains import NOT_ENOUGH_DATA, answer_with_citations, cited_numbers

log = get_logger("eval.ragas")
RAGAS_METRICS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]


class AppEmbeddings(Embeddings):
    """Adapts the app's embedder (bge-small) to LangChain's interface so RAGAS can use it."""

    def __init__(self) -> None:
        from app.rag.embeddings import get_embedder

        self.inner = get_embedder()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(text)


def run_pipeline(item: dict) -> dict:
    start = time.perf_counter()
    out = answer_with_citations(item["question"])
    seconds = time.perf_counter() - start
    contexts = out.get("contexts", [])
    cited = cited_numbers(out["answer"])
    expected = item["expected_sources"]
    return {
        "id": item["id"], "category": item["category"], "question": item["question"],
        "answer": out["answer"], "reference": item["ground_truth"], "contexts": [c["text"] for c in contexts],
        "seconds": round(seconds, 2), "low_confidence": out.get("low_confidence", False),
        "source_hit": any(source_hit([c["path"] for c in contexts], expected)) if expected else None,
        "citation_valid": (bool(cited) and all(1 <= n <= len(contexts) for n in cited)) if expected else None,
        "abstained": (NOT_ENOUGH_DATA.lower()[:30] in out["answer"].lower() or not contexts) if not expected else None,
        "error": out.get("error"),
        # Why a question missed: the filters the rewriter chose and the ones retrieval ended up using.
        "rewrite": out.get("rewrite"), "filters_used": out.get("filters_used"),
        "sources": [c["path"] for c in contexts],
    }


def patch_langchain_community() -> None:
    """ragas 0.4 imports `langchain_community.chat_models.vertexai`, which newer langchain-community
    releases removed. ragas only uses the class in an isinstance() check, so an empty stand-in is enough."""
    for module, name in [("langchain_community.chat_models.vertexai", "ChatVertexAI"),
                         ("langchain_community.llms.vertexai", "VertexAI")]:
        try:
            __import__(module)
        except ImportError:
            stub = types.ModuleType(module)
            setattr(stub, name, type(name, (), {}))
            sys.modules[module] = stub
    try:
        from langchain_community import llms

        llms.VertexAI  # noqa: B018 - lazy attribute; raises if the module behind it is gone
    except Exception:  # noqa: BLE001
        import langchain_community.llms as llms_module

        llms_module.VertexAI = sys.modules["langchain_community.llms.vertexai"].VertexAI


def ragas_scores(rows: list[dict]) -> list[dict]:
    """Score answerable rows with RAGAS; returns one dict of metric -> value per row."""
    patch_langchain_community()
    from ragas import EvaluationDataset, RunConfig, SingleTurnSample, evaluate
    from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall, ResponseRelevancy

    from app.core.llm import get_llm

    samples = [SingleTurnSample(user_input=r["question"], response=r["answer"], retrieved_contexts=r["contexts"] or [""],
                                reference=r["reference"]) for r in rows]
    result = evaluate(
        EvaluationDataset(samples=samples),
        metrics=[Faithfulness(), ResponseRelevancy(), LLMContextPrecisionWithReference(), LLMContextRecall()],
        llm=get_llm("judge"), embeddings=AppEmbeddings(),
        run_config=RunConfig(max_workers=1, timeout=180, max_retries=6, max_wait=60),
        show_progress=True, raise_exceptions=False,
    )
    df = result.to_pandas()
    rename = {"llm_context_precision_with_reference": "context_precision"}
    out = []
    for _, rec in df.iterrows():
        scores = {}
        for col in df.columns:
            name = rename.get(col, col)
            if name in RAGAS_METRICS:
                v = rec[col]
                scores[name] = None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), 3)
        out.append(scores)
    return out


def mean(values: list) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 3) if vals else None


def main() -> None:
    parser = argparse.ArgumentParser(description="RAG answer-quality evaluation")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--no-ragas", action="store_true", help="skip the LLM-judge metrics")
    args = parser.parse_args()

    items = load_jsonl("rag_testset.jsonl")[: args.limit]
    rows = []
    for item in items:
        row = run_pipeline(item)
        rows.append(row)
        print(f"{row['id']:<20} {row['seconds']:>5}s  source_hit={row['source_hit']}  cited_ok={row['citation_valid']}"
              + (f"  abstained={row['abstained']}" if row["abstained"] is not None else "")
              + (f"  filters={row['filters_used']}" if row["source_hit"] is False else ""))

    answerable = [r for r in rows if r["source_hit"] is not None and not r["error"]]
    if not args.no_ragas and answerable:
        try:
            for row, scores in zip(answerable, ragas_scores(answerable), strict=True):
                row.update(scores)
        except Exception as exc:  # noqa: BLE001 - keep the deterministic results even if the judge fails
            log.error("RAGAS failed: %s", exc)
            print(f"RAGAS failed ({exc}); saving the deterministic checks only. Try --limit 5 or rerun later.")

    by_category = {}
    for cat in sorted({r["category"] for r in rows}):
        group = [r for r in rows if r["category"] == cat]
        by_category[cat] = {m: mean([r.get(m) for r in group]) for m in RAGAS_METRICS}
    summary = {
        "questions": len(rows),
        **{m: mean([r.get(m) for r in answerable]) for m in RAGAS_METRICS},
        "source_hit_rate": mean([float(r["source_hit"]) for r in answerable]),
        "citation_valid_rate": mean([float(r["citation_valid"]) for r in answerable]),
        "abstain_rate_out_of_kb": mean([float(r["abstained"]) for r in rows if r["abstained"] is not None]),
        "avg_seconds": mean([r["seconds"] for r in rows]),
        "errors": sum(bool(r["error"]) for r in rows),
    }
    path = save_result("ragas", {"summary": summary, "by_category": by_category, "rows": rows})
    print("\n" + "\n".join(f"{k:>24}: {v}" for k, v in summary.items()) + f"\nSaved {path}")


if __name__ == "__main__":
    main()
