"""Cross-encoder reranker (bge-reranker-base), loaded lazily once per process.

A cross-encoder reads the query and the passage *together*, so it judges relevance
much better than comparing two separately computed embeddings, but it is too slow
to run over the whole corpus. We only rerank the ~20 fused candidates.

Scores are mapped to 0..1 with a sigmoid (if the model returns raw logits), so
`RAG_MIN_SCORE` means the same thing whatever the library version does by default.
Set `RERANKER_MODEL=none` to disable reranking (e.g. offline tests).
"""

import math
from functools import lru_cache

from app.core.config import get_settings


@lru_cache
def _load_model(model_name: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name)


def reranker_enabled() -> bool:
    """True unless RERANKER_MODEL is 'none'."""
    return get_settings().reranker_model.lower() != "none"


def _to_unit(scores: list[float]) -> list[float]:
    """Apply a sigmoid only if the scores are not already probabilities."""
    if all(0.0 <= s <= 1.0 for s in scores):
        return scores
    return [1.0 / (1.0 + math.exp(-s)) for s in scores]


def rerank_scores(query: str, passages: list[str], batch_size: int = 16) -> list[float]:
    """Relevance score in [0, 1] for each passage, in input order."""
    if not passages:
        return []
    model = _load_model(get_settings().reranker_model)
    raw = model.predict([(query, p) for p in passages], batch_size=batch_size, show_progress_bar=False)
    return _to_unit([float(s) for s in raw])
