"""Query rewriting (prompt D8) and cited answering (prompt D7) for Company Q&A.

    answer_with_citations("What does Zoho ask in round 2?")
    -> {"answer": "... [1][3]", "citations": [{"n": 1, "title": ..., "source_url": ...}], "low_confidence": False}
"""

import json
import re
import time
from typing import Literal

from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.topics import CANONICAL_TOPICS, EXTRA_TAGS
from app.rag.ingest import load_aliases
from app.rag.retriever import HybridRetriever, RetrievedChunk, SearchResult, get_retriever

log = get_logger(__name__)

NOT_ENOUGH_DATA = "I don't have enough interview data on this yet."


class QueryRewrite(BaseModel):
    """Structured output of the query-rewrite prompt."""

    query: str = Field(description="standalone search query")
    company: str | None = None
    round: str | None = None
    topic: str | None = None
    doc_type: Literal["experience", "jd", "cs_notes", "dsa", "hr"] | None = None

    def filters(self) -> dict:
        return {"company": self.company, "round": self.round, "topic": self.topic, "doc_type": self.doc_type}


def _history_text(history: list[BaseMessage] | list[dict] | None, question: str) -> str:
    """Last few turns as plain text, latest last."""
    lines = []
    for m in (history or [])[-6:]:
        role = getattr(m, "type", None) or m.get("role", "user")  # type: ignore[union-attr]
        content = getattr(m, "content", None) or m.get("content", "")  # type: ignore[union-attr]
        lines.append(f"{role}: {content}")
    lines.append(f"user: {question}")
    return "\n".join(lines)


def detect_company(text: str, known: list[str]) -> str | None:
    """Rule-based company detection from aliases (used when the LLM rewrite fails).

    Longest alias first, so "ola electric" wins over "ola".
    """
    lowered = f" {text.lower()} "
    known_set = set(known)
    for alias, canon in sorted(load_aliases().items(), key=lambda kv: -len(kv[0])):
        if canon in known_set and re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", lowered):
            return canon
    return None


def rewrite_query(question: str, history=None, target_companies: list[str] | None = None,
                  retriever: HybridRetriever | None = None) -> QueryRewrite:
    """Turn the latest message into a standalone query + filters (LLM, temperature 0).

    Falls back to the raw question plus rule-based company detection if the LLM call fails,
    so retrieval still works without an API key.
    """
    retriever = retriever or get_retriever()
    known = retriever.companies
    try:
        from app.core.llm import get_llm

        prompt = render_prompt(
            "query_rewrite", history=_history_text(history, question),
            target_companies=", ".join(target_companies or []) or "none",
            known_companies=", ".join(known), topics=", ".join(CANONICAL_TOPICS + EXTRA_TAGS))
        result: QueryRewrite = get_llm("cheap").with_structured_output(QueryRewrite).invoke(prompt)
        if result.company and result.company not in known:
            result.company = detect_company(result.company, known) or result.company
        return result
    except Exception as exc:  # noqa: BLE001 - degrade to rules instead of failing the user's turn
        log.warning("Query rewrite failed (%s); using rule-based fallback.", exc)
        return QueryRewrite(query=question, company=detect_company(question, known))


def format_context(chunks: list[RetrievedChunk]) -> str:
    """Numbered context blocks [1]..[k] with the metadata the prompt asks for."""
    blocks = []
    for n, c in enumerate(chunks, start=1):
        m = c.metadata
        head = (f"[{n}] company: {m.get('company') or '-'} | role: {m.get('role') or '-'} | "
                f"round: {m.get('round') or '-'} | year: {m.get('year') or '-'} | source: {m.get('title')}")
        blocks.append(f"{head}\n{c.text}")
    return "\n\n".join(blocks)


def cited_numbers(answer: str) -> set[int]:
    """Source numbers the answer cites: [2], [1][3] and the occasional [1, 3] all count."""
    return {int(n) for group in re.findall(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer) for n in group.split(",")}


def build_citations(chunks: list[RetrievedChunk], answer: str) -> list[dict]:
    """Citations for the [n] markers actually used in the answer (all chunks if none are used)."""
    used = cited_numbers(answer)
    out = []
    for n, c in enumerate(chunks, start=1):
        if not used or n in used:
            out.append({"n": n, "title": c.metadata.get("title", ""), "source_url": c.metadata.get("source_url", ""),
                        "company": c.metadata.get("company", ""), "round": c.metadata.get("round", "")})
    return out


def is_general_question(rewrite: QueryRewrite, result: SearchResult) -> bool:
    """A question with no company in it and nothing relevant in the knowledge base.

    These ("best platform to prepare?", "how do I start?") get the general-guidance prompt, which
    knows PlacementPilot's own features, instead of the "not enough interview data" fallback.
    """
    return result.low_confidence and not rewrite.company


def answer_with_citations(question: str, history=None, target_companies: list[str] | None = None,
                          k: int = 5, retriever: HybridRetriever | None = None) -> dict:
    """Rewrite -> retrieve -> answer with [n] citations. Never raises; errors become a message."""
    retriever = retriever or get_retriever()
    t0 = time.perf_counter()
    rewrite = rewrite_query(question, history, target_companies, retriever)
    t1 = time.perf_counter()
    result: SearchResult = retriever.search(rewrite.query, rewrite.filters(), k=k, relax_doc_type=True)
    t2 = time.perf_counter()
    general = is_general_question(rewrite, result)
    chunks = [] if result.low_confidence else result.chunks
    if general:
        prompt = render_prompt("general_answer", question=question)
    else:
        context = format_context(chunks) if chunks else "(no relevant context found)"
        prompt = render_prompt("rag_answer", context=context, question=question)
    try:
        from app.core.llm import get_llm

        # The "stream" tag lets the API forward this call's tokens to the browser as they arrive.
        answer = get_llm("agent").invoke(prompt, config={"tags": ["stream"]}).content
    except Exception as exc:  # noqa: BLE001
        log.error("Answer generation failed: %s", exc)
        return {"answer": f"{NOT_ENOUGH_DATA} (The language model is unavailable: {exc})", "citations": [],
                "low_confidence": True, "rewrite": rewrite.model_dump(), "error": str(exc)}
    t3 = time.perf_counter()
    # Per-stage timings make slow turns easy to diagnose from the server log.
    log.info("company_qa timings: rewrite %.2fs, retrieve %.2fs, answer %.2fs (general=%s)",
             t1 - t0, t2 - t1, t3 - t2, general)
    answer = str(answer)
    return {
        "answer": answer,
        "citations": build_citations(chunks, answer) if chunks else [],
        "low_confidence": result.low_confidence,
        "general": general,
        "fallback_used": result.fallback_used,
        "rewrite": rewrite.model_dump(),
        "filters_used": result.filters_used,
        # Raw context for evaluation (RAGAS needs the exact passages the answer was written from).
        "contexts": [{"text": c.text, "path": c.metadata.get("path", "")} for c in chunks],
    }


def debug_dump(result: dict) -> str:
    """Pretty JSON for CLI output."""
    return json.dumps(result, indent=2, ensure_ascii=False)
