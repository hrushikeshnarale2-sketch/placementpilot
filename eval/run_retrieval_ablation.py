"""Retrieval ablation: BM25 vs dense vs hybrid (RRF) vs hybrid + cross-encoder rerank.

No LLM needed. For every test question with known sources we check whether the right file shows up in the
top k, and how high:
    hit@k   share of questions with at least one chunk from an expected source in the top k
    MRR     mean of 1 / rank of the first correct chunk (0 if none)
    P@k     share of the top-k chunks that come from an expected source
The test set's filters stand in for what the query-rewrite step extracts, and one extra run drops them
to show what metadata filtering adds.

    python eval/run_retrieval_ablation.py            # writes eval/results/retrieval_ablation.json
"""

import argparse
import time

from common import load_jsonl, save_result, source_hit

from app.rag.retriever import HybridRetriever

MODES = ["bm25", "dense", "hybrid", "hybrid_rerank"]


def score_question(retriever: HybridRetriever, item: dict, mode: str, k: int, use_filters: bool) -> dict:
    start = time.perf_counter()
    result = retriever.search(item["question"], item["filters"] if use_filters else {}, k=k, mode=mode)
    seconds = time.perf_counter() - start
    hits = source_hit([c.metadata.get("path", "") for c in result.chunks], item["expected_sources"])
    first = next((i for i, h in enumerate(hits, start=1) if h), None)
    return {"id": item["id"], "hit": first is not None, "rr": 1 / first if first else 0.0,
            "precision": sum(hits) / k, "seconds": seconds, "low_confidence": result.low_confidence}


def summarise(rows: list[dict]) -> dict:
    n = len(rows) or 1
    return {"hit_at_k": round(sum(r["hit"] for r in rows) / n, 3), "mrr": round(sum(r["rr"] for r in rows) / n, 3),
            "precision_at_k": round(sum(r["precision"] for r in rows) / n, 3),
            "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 3)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args()

    items = load_jsonl("rag_testset.jsonl")
    answerable = [i for i in items if i["expected_sources"]]
    unanswerable = [i for i in items if not i["expected_sources"]]
    retriever = HybridRetriever()
    retriever.search("warm up", {}, k=1)  # load the embedder and reranker before timing

    runs = [(m, True) for m in MODES] + [("hybrid_rerank", False)]
    table, per_question = [], {}
    for mode, use_filters in runs:
        name = mode + ("" if use_filters else " (no filters)")
        rows = [score_question(retriever, i, mode, args.k, use_filters) for i in answerable]
        table.append({"setting": name, **summarise(rows)})
        per_question[name] = rows
        print(f"{name:28s} hit@{args.k}={table[-1]['hit_at_k']:.2f}  MRR={table[-1]['mrr']:.2f}  "
              f"P@{args.k}={table[-1]['precision_at_k']:.2f}  {table[-1]['avg_seconds']:.2f}s")

    # Questions the knowledge base cannot answer should be flagged low-confidence (needs the reranker).
    flagged = [score_question(retriever, i, "hybrid_rerank", args.k, True)["low_confidence"] for i in unanswerable]
    path = save_result("retrieval_ablation", {"k": args.k, "questions": len(answerable), "table": table,
                                              "unanswerable_flagged": f"{sum(flagged)}/{len(flagged)}",
                                              "per_question": per_question})
    print(f"Out-of-knowledge-base questions flagged low-confidence: {sum(flagged)}/{len(flagged)}")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
