"""Auto-tag chunks that have no topic_tags, using a cheap LLM call (cached on disk).

Most of our files already carry `(topic: ...)` markers, so this only runs for the
few that don't. If no LLM is configured, chunks are left untagged and a warning is logged.
"""

import hashlib

from pydantic import BaseModel, Field

from app.core.cache import get_cache
from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.topics import ALL_TAGS, normalize_topic
from app.rag.chunk_store import Chunk

log = get_logger(__name__)


class TopicTags(BaseModel):
    """Structured output for the tagger prompt."""

    tags: list[str] = Field(default_factory=list, description="topic names from the allowed list")


def _clean(tags: list[str]) -> list[str]:
    """Normalise to canonical names and drop anything not in the allowed list."""
    out: list[str] = []
    for t in tags:
        canon = normalize_topic(t)
        if canon in ALL_TAGS and canon not in out:
            out.append(canon)
    return out[:6]


def tag_text(text: str) -> list[str]:
    """Ask the LLM for topic tags (cached by text hash, so re-ingests cost nothing)."""
    key = "topic_tags:" + hashlib.sha256(text.encode()).hexdigest()
    cache = get_cache()
    if (hit := cache.get(key)) is not None:
        return hit
    from app.core.llm import get_llm

    llm = get_llm("cheap").with_structured_output(TopicTags)
    result = llm.invoke(render_prompt("topic_tagger", topics=", ".join(sorted(ALL_TAGS)), text=text[:3000]))
    tags = _clean(result.tags)
    cache.set(key, tags)
    return tags


# JDs are matched on skills (resume keyword extraction), not DSA topics, so they are never tagged.
# Tagging hundreds of JD chunks would also burn through free-tier LLM rate limits during ingest.
TAGGED_DOC_TYPES = {"experience", "cs_notes", "dsa", "hr"}


def auto_tag_chunks(chunks: list[Chunk]) -> int:
    """Fill `topic_tags` for untagged chunks in place. Returns how many were tagged."""
    untagged = [c for c in chunks if not c.metadata.get("topic_tags")
                and c.metadata.get("doc_type") in TAGGED_DOC_TYPES]
    if not untagged:
        return 0
    done = 0
    for c in untagged:
        try:
            c.metadata["topic_tags"] = ",".join(tag_text(c.text))
            done += 1
        except Exception as exc:  # noqa: BLE001 - tagging is optional; ingestion must not fail
            log.warning("Auto-tagging skipped (%s). %d chunks stay untagged.", exc, len(untagged) - done)
            break
    return done
