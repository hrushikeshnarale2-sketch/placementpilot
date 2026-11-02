"""The `Chunk` record and the `data/chunks.jsonl` file that BM25 is built from.

Chroma holds the vectors; chunks.jsonl holds the same chunks as plain JSON so
BM25 (and tests) can load them without touching Chroma.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from app.core.config import PROJECT_ROOT

CHUNKS_PATH = PROJECT_ROOT / "data" / "chunks.jsonl"


@dataclass
class Chunk:
    """A retrievable piece of a knowledge-base document."""

    chunk_id: str
    text: str
    metadata: dict

    @property
    def topic_tags(self) -> list[str]:
        """Topic tags as a list (Chroma stores them comma-joined)."""
        return [t for t in self.metadata.get("topic_tags", "").split(",") if t]


def read_chunks(path: Path = CHUNKS_PATH) -> list[Chunk]:
    """Load all chunks from a JSONL file (empty list if it doesn't exist)."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [Chunk(**json.loads(line)) for line in f if line.strip()]


def write_chunks(chunks: list[Chunk], path: Path = CHUNKS_PATH,
                 replace_doc_types: set[str] | None = None) -> None:
    """Write chunks to JSONL.

    With `replace_doc_types=None` the file is overwritten. Otherwise existing chunks of
    other doc types are kept and new chunks replace those with the same chunk_id, so a
    partial re-ingest never duplicates or drops unrelated chunks.
    """
    merged: dict[str, Chunk] = {}
    if replace_doc_types is not None:
        for old in read_chunks(path):
            if old.metadata.get("doc_type") not in replace_doc_types:
                merged[old.chunk_id] = old
    for c in chunks:
        merged[c.chunk_id] = c
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in merged.values():
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
