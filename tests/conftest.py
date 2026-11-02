"""Shared fixtures: an offline knowledge base (hash embeddings, in-memory Chroma)."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def kb_chunks(monkeypatch):
    """Chunks built from tests/fixtures/kb with the real chunkers."""
    from app.rag import ingest

    aliases = json.loads((FIXTURES / "kb_aliases.json").read_text())
    monkeypatch.setattr(ingest, "load_aliases", lambda: {k.lower(): v for k, v in aliases.items()})
    monkeypatch.setattr(ingest, "PROJECT_ROOT", FIXTURES)
    docs = ingest.load_documents(raw_dir=FIXTURES / "kb")
    return [c for d in docs for c in ingest.chunk_document(d)]


@pytest.fixture
def retriever(kb_chunks):
    """HybridRetriever over the fixture chunks, using an in-memory Chroma collection."""
    import uuid

    import chromadb

    from app.rag.embeddings import HashEmbedder
    from app.rag.retriever import HybridRetriever

    embedder = HashEmbedder()
    client = chromadb.EphemeralClient()
    col = client.create_collection(f"test_{uuid.uuid4().hex}", metadata={"hnsw:space": "cosine"})
    col.add(ids=[c.chunk_id for c in kb_chunks], documents=[c.text for c in kb_chunks],
            metadatas=[c.metadata for c in kb_chunks], embeddings=embedder.embed_documents([c.text for c in kb_chunks]))
    return HybridRetriever(chunks=kb_chunks, collection=col, embedder=embedder)
