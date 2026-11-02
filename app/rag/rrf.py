"""Reciprocal rank fusion (Cormack et al., 2009).

score(d) = sum over ranked lists of 1 / (k + rank(d)), with rank starting at 1.
Documents that appear high in *either* list rise to the top; k=60 damps the
influence of the very first positions. Own implementation (~20 lines) to avoid
depending on a library API that keeps moving.
"""

from collections.abc import Sequence


def reciprocal_rank_fusion(ranked_lists: Sequence[Sequence[str]], k: int = 60) -> list[tuple[str, float]]:
    """Fuse several ranked lists of ids into one list of (id, score), best first.

    Ties are broken by first appearance, so the output is deterministic.
    """
    if k < 0:
        raise ValueError("k must be non-negative")
    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    order = 0
    for ranking in ranked_lists:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
            if doc_id not in first_seen:
                first_seen[doc_id] = order
                order += 1
    return sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))
