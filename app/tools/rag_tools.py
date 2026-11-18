"""Knowledge-base tools: retrieve_jd and retrieve_company_questions (Part A9 #3, #7)."""

import json
import re

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.config import PROJECT_ROOT
from app.rag.retriever import RetrievedChunk, get_retriever
from app.tools.common import tool_error

TOPIC_MARKER = re.compile(r"\s*\(topic: ([^)\n]{0,200})\)")  # bounded: no rescans to the end of text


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
            "round_name": m.get("round_name", ""),  # the heading, e.g. "Round 4 — Technical + HR Interview"
            "topic_tags": tags or chunk.topic_tags,
            "company": m.get("company", ""),
            "role": m.get("role", ""),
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


ROLE_SKILLS_PATH = PROJECT_ROOT / "data" / "role_skills.json"


def role_demand(role: str | None) -> dict | None:
    """Skill demand for the closest role in data/role_skills.json (share of postings mentioning each skill)."""
    if not role or not ROLE_SKILLS_PATH.exists():
        return None
    table = json.loads(ROLE_SKILLS_PATH.read_text(encoding="utf-8"))
    words = set(re.findall(r"[a-z]+", role.lower()))
    best = max(table, key=lambda r: len(words & set(re.findall(r"[a-z]+", r.lower()))), default=None)
    if best is None or not words & set(re.findall(r"[a-z]+", best.lower())):
        return None
    return {"role": best, **table[best]}


def find_jd(company: str | None, role: str | None) -> dict:
    """Company-specific JD if we have one, else a generic JD for the role (flagged `generic`)."""
    retriever = get_retriever()
    query = f"{company or ''} {role or ''} job description skills requirements"
    if company:
        result = retriever.search(query, {"company": company, "doc_type": "jd"}, k=3)
        hits = [c for c in result.chunks if c.metadata.get("company", "").lower() == company.lower()]
        if hits:
            return _jd_payload(hits[0], generic=False, role=role)
    if role:
        result = retriever.search(query, {"company": "Generic", "doc_type": "jd"}, k=3)
        if result.chunks and result.filters_used.get("company") == "Generic":
            return _jd_payload(result.chunks[0], generic=True, role=role)
    return tool_error(f"No job description for {company or role} in the knowledge base.",
                      "Ask the student to paste the JD, or give a role (e.g. 'Software Engineer') for a generic one.")


def full_text(chunk: RetrievedChunk) -> str:
    """Rebuild the whole document a chunk came from (long JDs are split into several chunks).

    Every chunk starts with the same title line, so it is kept once.
    """
    parts = [c for c in get_retriever().chunks if c.metadata.get("path") == chunk.metadata.get("path")]
    if not parts:
        return chunk.text
    header = parts[0].text.split("\n", 1)[0]
    bodies = [c.text.split("\n", 1)[1] if "\n" in c.text else "" for c in parts]
    return header + "\n" + "\n".join(bodies)


def _jd_payload(chunk: RetrievedChunk, generic: bool, role: str | None) -> dict:
    m = chunk.metadata
    return {"jd_text": full_text(chunk), "source_url": m.get("source_url", ""), "company": m.get("company"),
            "role": m.get("role"), "generic": generic, "role_demand": role_demand(role or m.get("role")),
            "note": "No company-specific JD found; this is a generic posting for the role." if generic else ""}


class RetrieveJDArgs(BaseModel):
    company: str | None = Field(default=None, description="company name")
    role: str | None = Field(default=None, description="role title, e.g. 'Software Engineer' or 'Data Analyst'")


@tool("retrieve_jd", args_schema=RetrieveJDArgs)
def retrieve_jd(company: str | None = None, role: str | None = None) -> dict:
    """Find a job description: the company's own JD if stored, otherwise a real generic posting for the role
    (`generic: true`). Also returns `role_demand`: how often each skill appears across postings for that role."""
    if not (company or role):
        return tool_error("Give a company or a role.", "Ask which company and role the student is targeting.")
    try:
        return find_jd(company, role)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"JD retrieval failed: {exc}", "Run `make ingest` to build the knowledge base.")
