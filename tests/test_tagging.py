from app.rag import tagging
from app.rag.chunk_store import Chunk


def test_jd_chunks_are_never_sent_to_the_llm(monkeypatch):
    calls = []
    monkeypatch.setattr(tagging, "tag_text", lambda text: calls.append(text) or ["arrays"])
    chunks = [Chunk(chunk_id="1", text="jd text", metadata={"doc_type": "jd", "topic_tags": ""}),
              Chunk(chunk_id="2", text="round text", metadata={"doc_type": "experience", "topic_tags": ""})]
    assert tagging.auto_tag_chunks(chunks) == 1
    assert calls == ["round text"]
    assert chunks[0].metadata["topic_tags"] == "" and chunks[1].metadata["topic_tags"] == "arrays"
