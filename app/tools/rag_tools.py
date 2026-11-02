"""Knowledge-base tools: retrieve_jd and retrieve_company_questions (Part A9 #3, #7)."""

import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.rag.retriever import RetrievedChunk, get_retriever
from app.tools.common import tool_error

TOPIC_MARKER = re.compile(r"\s*\(topic: ([^)]*)\)")


def split_questions(chunk: RetrievedChunk) -> list[dict]:
    """Turn one round chunk into question items.

    Bullet lines ("- ...") become separate questions with their own topic tags; a round
    written as a paragraph becomes one item tagged with the round's tags.
    """
    m = chunk.metadata
    body = chunk.text.split("\n", 1)[1] if "\n" in chunk.text else chunk.text  # drop the "Company: ..." prefix
    bullets = [line[2:].strip() for line in body.splitlines() if line.startswith("- ")]
    items = []
    for text in bullets or [body.strip()]:
        tags = [t.strip() for found in TOPIC_MARKER.findall(text) for t in found.split(",") if t.strip()]
        items.append({
            "question": TOPIC_MARKER.sub("", text).strip(),
            "round": m.get("round", ""),
            "topic_tags": tags or chunk.topic_tags,
            "company": m.get("company", ""),
            "year": m.get("year"),
            "source_url": m.get("source_url", ""),
            "title": m.get("title", ""),
        })
    return items


def company_questions(company: str, round: str | None = None, topic: str | None = None, k: int = 8) -> dict:
    """Plain function behind the tool (also used by the coding agent and interview subgraph)."""
    query = " ".join(filter(None, [company, round, topic, "interview questions asked"]))
    result = get_retriever().search(query, {"company": company, "round": round, "topic": topic,
                                            "doc_type": "experience"}, k=k)
    if not result.chunks or "company" not in result.filters_used:
        return {"questions": [], "company": company, "low_confidence": True,
                "note": f"No interview experiences for {company} in the knowledge base yet."}
    questions = [q for c in result.chunks if c.metadata.get("round") != "overview" for q in split_questions(c)]
    return {"questions": questions, "company": company, "low_confidence": result.low_confidence,
            "fallback_used": result.fallback_used, "filters_used": result.filters_used}


class CompanyQuestionsArgs(BaseModel):
    company: str = Field(description="company name, e.g. 'Amazon' or 'TCS'")
    round: str | None = Field(default=None, description="oa | aptitude | coding | technical | managerial | hr")
    topic: str | None = Field(default=None, description="canonical topic, e.g. 'dynamic programming'")
    k: int = Field(default=8, ge=1, le=20, description="how many round chunks to retrieve")


@tool("retrieve_company_questions", args_schema=CompanyQuestionsArgs)
def retrieve_company_questions(company: str, round: str | None = None, topic: str | None = None, k: int = 8) -> dict:
    """Get real interview questions a company has asked (from summarised interview experiences), optionally
    for one round or topic. Returns {"questions": [{question, round, topic_tags, source_url, ...}]}."""
    try:
        return company_questions(company, round, topic, k)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Question retrieval failed: {exc}", "Run `make ingest` to build the knowledge base.")


class RetrieveJDArgs(BaseModel):
    company: str = Field(description="company name")
    role: str | None = Field(default=None, description="role title, e.g. 'SDE' or 'Data Analyst'")


@tool("retrieve_jd", args_schema=RetrieveJDArgs)
def retrieve_jd(company: str, role: str | None = None) -> dict:
    """Find a job description for a company (and role) in the knowledge base.
    Returns {jd_text, source_url, company, role}, or an error if none is stored."""
    try:
        result = get_retriever().search(f"{company} {role or ''} job description skills",
                                         {"company": company, "doc_type": "jd"}, k=3)
        hits = [c for c in result.chunks if c.metadata.get("company", "").lower() == company.lower()]
        if not hits:
            return tool_error(f"No job description for {company} in the knowledge base.",
                              "Ask the student to paste the JD, or score against a generic SDE JD for their role.")
        best = hits[0]
        return {"jd_text": best.text, "source_url": best.metadata.get("source_url", ""),
                "company": best.metadata.get("company"), "role": best.metadata.get("role")}
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"JD retrieval failed: {exc}", "Run `make ingest` to build the knowledge base.")
