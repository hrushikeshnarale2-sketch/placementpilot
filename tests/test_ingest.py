"""Chunking and chunk-store tests (Phase 2 acceptance)."""

from app.rag import ingest
from app.rag.chunk_store import Chunk, read_chunks, write_chunks


def test_experience_has_one_chunk_per_round_plus_overview(kb_chunks):
    acme = [c for c in kb_chunks if c.metadata["company"] == "Acme Corp"]
    rounds = [c.metadata["round"] for c in acme]
    assert rounds == ["oa", "technical", "hr", "overview"]


def test_round_chunk_metadata_and_prefix(kb_chunks):
    oa = next(c for c in kb_chunks if c.metadata["company"] == "Acme Corp" and c.metadata["round"] == "oa")
    assert oa.text.startswith("Company: Acme Corp | Role: SDE | Round: oa")
    assert oa.metadata["topic_tags"] == "arrays,dynamic programming"  # per-round tags, not file tags
    assert oa.metadata["year"] == 2024
    assert oa.metadata["source_url"] == "https://example.com/acme"
    assert oa.metadata["chunk_id"] == oa.chunk_id
    assert all(v is not None for v in oa.metadata.values())  # Chroma rejects None


def test_company_alias_normalised(kb_chunks):
    assert {c.metadata["company"] for c in kb_chunks} == {"Acme Corp", "Globex", "Generic"}


def test_jd_kept_as_single_chunk(kb_chunks):
    jd = [c for c in kb_chunks if c.metadata["doc_type"] == "jd" and c.metadata["company"] == "Globex"]
    assert len(jd) == 1 and "sql" in jd[0].text


def test_chunk_ids_are_deterministic():
    assert ingest.make_chunk_id("a.md", 0) == ingest.make_chunk_id("a.md", 0)
    assert ingest.make_chunk_id("a.md", 0) != ingest.make_chunk_id("a.md", 1)


def test_write_chunks_does_not_duplicate_and_keeps_other_types(tmp_path):
    path = tmp_path / "chunks.jsonl"
    exp = Chunk("e1", "exp", {"doc_type": "experience"})
    jd = Chunk("j1", "jd", {"doc_type": "jd"})
    write_chunks([exp, jd], path=path)
    write_chunks([Chunk("e1", "exp v2", {"doc_type": "experience"})], path=path, replace_doc_types={"experience"})
    got = {c.chunk_id: c.text for c in read_chunks(path)}
    assert got == {"e1": "exp v2", "j1": "jd"}
