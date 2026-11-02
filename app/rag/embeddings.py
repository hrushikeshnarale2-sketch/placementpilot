"""Embedding backends.

- `SentenceTransformerEmbedder`: the real one (bge-small, normalised vectors).
  bge models work best when *queries* carry an instruction prefix and documents don't.
- `HashEmbedder`: a tiny deterministic bag-of-words hasher. It needs no model
  download, so tests and offline CI can run the whole RAG pipeline. Select it with
  `EMBEDDING_MODEL=hash`. It is NOT meant for real retrieval quality.
"""

import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder(Protocol):
    """Anything that turns text into vectors."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Wraps `sentence_transformers.SentenceTransformer` (imported lazily: torch is heavy)."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.query_prefix = BGE_QUERY_PREFIX if "bge" in model_name.lower() else ""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vecs = self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        return vecs.tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([self.query_prefix + text])[0]


class HashEmbedder:
    """Deterministic hashed bag-of-words vectors (offline / test use only)."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            idx = int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dim
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


@lru_cache
def get_embedder() -> Embedder:
    """Return the configured embedder (cached: loading a model takes seconds)."""
    name = get_settings().embedding_model
    if name == "hash":
        return HashEmbedder()
    return SentenceTransformerEmbedder(name)


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity of two vectors (works for unnormalised input too)."""
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)
