"""Hybrid retriever: dense (Chroma) + BM25, fused with RRF, then cross-encoder rerank.

    HybridRetriever().search("Zoho round 2 questions", {"company": "Zoho"}, k=5)

Modes (for the ablation study in eval/):
- "bm25":           keyword search only
- "dense":          Chroma vector search only
- "hybrid":         dense + BM25 fused with RRF
- "hybrid_rerank":  hybrid, then rerank the fused top-20 with the cross-encoder (default)

Filters: company, round, doc_type (exact match) and topic (must be in the chunk's tags).
If the filters find nothing we retry without round/topic, then without company (and, for the chat's guessed
filters, without doc_type), and set `fallback_used`; losing the company also sets `low_confidence`.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.topics import normalize_topic
from app.rag.chunk_store import CHUNKS_PATH, Chunk, read_chunks
from app.rag.rrf import reciprocal_rank_fusion

log = get_logger(__name__)

Mode = Literal["bm25", "dense", "hybrid", "hybrid_rerank"]
CANDIDATES = 20
FILTER_KEYS = ("company", "round", "topic", "doc_type")


class RetrievedChunk(BaseModel):
    """A chunk returned by search, with the scores that explain its position."""

    chunk_id: str
    text: str
    metadata: dict
    rrf_score: float = 0.0
    rerank_score: float | None = None

    @property
    def topic_tags(self) -> list[str]:
        return [t for t in self.metadata.get("topic_tags", "").split(",") if t]


class SearchResult(BaseModel):
    """Search output plus the confidence flags the answer chain needs."""

    chunks: list[RetrievedChunk] = Field(default_factory=list)
    low_confidence: bool = False
    fallback_used: bool = False
    filters_used: dict = Field(default_factory=dict)


def tokenize(text: str) -> list[str]:
    """Lower-case alphanumeric tokens for BM25 (keeps things like 'b+' as 'b')."""
    return re.findall(r"[a-z0-9]+", text.lower())


def clean_filters(filters: dict | None) -> dict:
    """Drop empty values and normalise round/topic spellings."""
    out: dict = {}
    for key in FILTER_KEYS:
        value = (filters or {}).get(key)
        if value in (None, "", "null"):
            continue
        if key == "round":
            value = str(value).replace("_", " ").lower()
        if key == "topic":
            value = normalize_topic(str(value)) or str(value).lower()
        out[key] = value
    return out


def matches(meta: dict, filters: dict) -> bool:
    """True if a chunk's metadata satisfies every filter."""
    for key, value in filters.items():
        if key == "topic":
            if value not in meta.get("topic_tags", "").split(","):
                return False
        elif str(meta.get(key, "")).lower() != str(value).lower():
            return False
    return True


def _chroma_where(filters: dict) -> dict | None:
    """Exact-match filters as a Chroma `where`. Topic is applied afterwards in Python
    because Chroma cannot test membership in a comma-joined string."""
    clauses = [{k: v} for k, v in filters.items() if k in ("company", "round", "doc_type")]
    if not clauses:
        return None
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}


class HybridRetriever:
    """Loads chunks once; builds BM25 per query over the filtered subset (corpus is small)."""

    def __init__(self, chunks: list[Chunk] | None = None, collection=None, embedder=None) -> None:
        self.chunks = chunks if chunks is not None else read_chunks(CHUNKS_PATH)
        self.by_id = {c.chunk_id: c for c in self.chunks}
        self._collection = collection
        self._embedder = embedder
        if not self.chunks:
            log.warning("Knowledge base is empty. Run: python -m app.rag.ingest --rebuild")

    # -- lazily created heavy objects --
    @property
    def collection(self):
        if self._collection is None:
            from app.rag.ingest import get_collection

            self._collection = get_collection()
        return self._collection

    @property
    def embedder(self):
        if self._embedder is None:
            from app.rag.embeddings import get_embedder

            self._embedder = get_embedder()
        return self._embedder

    @property
    def companies(self) -> list[str]:
        """Companies present in the knowledge base (for query rewriting)."""
        return sorted({c.metadata.get("company", "") for c in self.chunks} - {""})

    # -- individual rankers --
    def dense_search(self, query: str, filters: dict, n: int = CANDIDATES) -> list[str]:
        """Ids of the top-n chunks by vector similarity within the filters."""
        if not self.chunks:
            return []
        # Fetch extra when a topic filter will remove some results afterwards.
        fetch = min(len(self.chunks), n * 4 if "topic" in filters else n)
        res = self.collection.query(query_embeddings=[self.embedder.embed_query(query)],
                                    n_results=max(fetch, 1), where=_chroma_where(filters))
        ids = [i for i in res["ids"][0] if i in self.by_id and matches(self.by_id[i].metadata, filters)]
        return ids[:n]

    def bm25_search(self, query: str, filters: dict, n: int = CANDIDATES) -> list[str]:
        """Ids of the top-n chunks by BM25 keyword score within the filters."""
        subset = [c for c in self.chunks if matches(c.metadata, filters)]
        if not subset:
            return []
        bm25 = BM25Okapi([tokenize(c.text) for c in subset])
        scores = bm25.get_scores(tokenize(query))
        ranked = sorted(zip(subset, scores, strict=True), key=lambda pair: -pair[1])
        return [c.chunk_id for c, s in ranked[:n] if s > 0]

    # -- main entry point --
    def _search_once(self, query: str, filters: dict, k: int, mode: Mode) -> list[RetrievedChunk]:
        if mode == "bm25":
            ranked = self.bm25_search(query, filters)
            fused = [(cid, 1.0 / (60 + r)) for r, cid in enumerate(ranked, start=1)]
            return [RetrievedChunk(chunk_id=cid, text=self.by_id[cid].text, metadata=self.by_id[cid].metadata,
                                   rrf_score=score) for cid, score in fused[:k]]
        dense = self.dense_search(query, filters)
        if mode == "dense":
            fused = [(cid, 1.0 / (60 + r)) for r, cid in enumerate(dense, start=1)]
        else:
            fused = reciprocal_rank_fusion([dense, self.bm25_search(query, filters)])
        candidates = [RetrievedChunk(chunk_id=cid, text=self.by_id[cid].text, metadata=self.by_id[cid].metadata,
                                     rrf_score=score) for cid, score in fused[:CANDIDATES]]
        if mode == "hybrid_rerank" and candidates:
            from app.rag.reranker import rerank_scores, reranker_enabled

            if reranker_enabled():
                # The cross-encoder is the slowest step on a laptop CPU, so only the top RERANK_TOP_N go through it.
                candidates = candidates[:get_settings().rerank_top_n]
                for chunk, score in zip(candidates, rerank_scores(query, [c.text for c in candidates]), strict=True):
                    chunk.rerank_score = score
                candidates.sort(key=lambda c: -(c.rerank_score or 0.0))
        return candidates[:k]

    def search(self, query: str, filters: dict | None = None, k: int = 5, mode: Mode = "hybrid_rerank",
               relax_doc_type: bool = False) -> SearchResult:
        """Retrieve the k best chunks, applying the fallback cascade if a company filter finds nothing."""
        wanted = clean_filters(filters)
        # Relax the narrowest filters first: 1) drop round/topic, 2) drop the company (doc_type kept).
        # With relax_doc_type (the chat's guessed filters) we then also drop doc_type, so a wrong guess by the
        # query rewriter costs precision rather than the whole answer. Tools that need one doc type keep it.
        relaxed = [
            {key: v for key, v in wanted.items() if key in ("company", "doc_type")},
            {key: v for key, v in wanted.items() if key == "doc_type"},
        ]
        if relax_doc_type:
            relaxed += [{key: v for key, v in wanted.items() if key == "company"}, {}]
        attempts = [wanted]
        for f in relaxed:
            if f not in attempts:
                attempts.append(f)

        for i, used in enumerate(attempts):
            chunks = self._search_once(query, used, k, mode)
            if chunks:
                lost_company = "company" in wanted and "company" not in used
                return SearchResult(chunks=chunks, fallback_used=i > 0, filters_used=used,
                                    low_confidence=lost_company or self._is_low_confidence(chunks))
        return SearchResult(chunks=[], low_confidence=True, fallback_used=len(attempts) > 1, filters_used=wanted)

    @staticmethod
    def _is_low_confidence(chunks: list[RetrievedChunk]) -> bool:
        """Low confidence when the best rerank score is under RAG_MIN_SCORE (only if reranked)."""
        best = chunks[0].rerank_score if chunks else None
        return best is not None and best < get_settings().rag_min_score


_default: HybridRetriever | None = None


def get_retriever() -> HybridRetriever:
    """Process-wide retriever (chunks + BM25 inputs are loaded once)."""
    global _default
    if _default is None:
        _default = HybridRetriever()
    return _default
