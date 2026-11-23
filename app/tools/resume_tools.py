"""Resume tools: parse_resume, extract_jd_keywords, ats_score, rewrite_bullets (Part A9 #1-2).

The ATS score is pure Python (formula in A9) so the same resume + JD always gets the
same score. The LLM is used only to read the resume, pick JD keywords and rewrite bullets.
"""

import math
import re
from pathlib import Path

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.guard import fence, find_pii, mask_pii
from app.core.keywords import IMPLIES, SKILL_VOCAB, SOFT_SKILLS, normalize_keyword, text_contains, vocab_keywords, words_present
from app.core.logging import get_logger
from app.core.prompts import render_prompt
from app.core.schemas import ATSReport, BulletRewrites, JDKeywords, ResumeData, ResumeFields
from app.tools.common import tool_error

log = get_logger(__name__)

WEIGHTS = {"keyword": 0.40, "semantic": 0.25, "section": 0.15, "impact": 0.10, "format": 0.10}
SEMANTIC_LOW, SEMANTIC_HIGH = 0.30, 0.85
# Full marks before 100% coverage, as resume scanners do: matching about 3 in 4 hard skills is a strong
# match (nobody has every tool a JD lists), and half of bullets with a number is already a strong resume.
KEYWORD_FULL = 0.75
IMPACT_FULL = 0.5
LONG_BULLET_WORDS = 35
MAX_PAGES = 10  # a resume is 1-2 pages; a 300-page PDF would only freeze parsing
WEAK_VERBS = ("worked on", "responsible for", "helped", "involved in", "did", "made", "was part of", "assisted")


# ---------- text extraction ----------

def extract_text(file_path: str) -> tuple[str, int]:
    """Return (text, page_count) for a PDF or DOCX.

    DOCX has no fixed pages, so page_count is estimated at ~500 words per page.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"No file at {file_path}")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        import pymupdf

        with pymupdf.open(path) as doc:
            if doc.page_count > MAX_PAGES:
                raise ValueError(f"The PDF has {doc.page_count} pages; a resume should be at most {MAX_PAGES}.")
            return "\n".join(page.get_text() for page in doc), doc.page_count
    if suffix == ".docx":
        import docx

        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs]
        parts += [cell.text for table in d.tables for row in table.rows for cell in row.cells]
        text = "\n".join(p for p in parts if p.strip())
        return text, max(1, math.ceil(len(text.split()) / 500))
    raise ValueError(f"Unsupported file type '{suffix}'. Upload a PDF or DOCX.")


def parse_resume_file(file_path: str) -> ResumeData:
    """Extract text, then let the LLM structure it (prompt D9, temperature 0).

    Cached by file content hash, so the resume agent can pass a path to several tools
    without paying for (or re-randomising) the LLM parse each time.
    """
    import hashlib

    from app.core.cache import get_cache
    from app.core.llm import get_llm

    text, pages = extract_text(file_path)
    key = "resume:" + hashlib.sha256(Path(file_path).read_bytes()).hexdigest()
    cache = get_cache()
    if (hit := cache.get(key)) is not None:
        return ResumeData(**hit)
    if len(text.strip()) < 50:
        raise ValueError("The file has almost no extractable text (is it a scanned image?).")
    # Email and phone never leave the machine: the LLM sees [EMAIL]/[PHONE] and Python fills in the real values.
    fields: ResumeFields = get_llm("cheap").with_structured_output(ResumeFields).invoke(
        render_prompt("resume_parser", resume_text=fence(mask_pii(text[:15000]), "resume")))
    pii = find_pii(text)
    contact = {"email": pii["email"][0] if pii["email"] else None, "phone": pii["phone"][0] if pii["phone"] else None}
    data = ResumeData(**{**fields.model_dump(), **contact}, raw_text=text, page_count=pages)
    cache.set(key, data.model_dump())
    return data


def load_resume(resume: dict | None, resume_path: str | None) -> ResumeData:
    """Resume from a dict, or parse it from a path (agents pass the path to keep tool calls small)."""
    if resume:
        return ResumeData(**resume)
    if resume_path:
        return parse_resume_file(resume_path)
    raise ValueError("Give either `resume` or `resume_path`.")


# ---------- JD keywords ----------

def get_jd_keywords(jd_text: str, use_llm: bool = True) -> JDKeywords:
    """LLM keyword extraction (D10), normalised with the synonym map; vocabulary fallback without an LLM."""
    if use_llm:
        try:
            from app.core.llm import get_llm

            raw: JDKeywords = get_llm("cheap").with_structured_output(JDKeywords).invoke(
                render_prompt("jd_keywords", jd_text=fence(jd_text[:8000], "job_description")))
            return _normalise_jd_keywords(raw)
        except Exception as exc:  # noqa: BLE001 - fall back to deterministic extraction
            log.warning("JD keyword LLM failed (%s); using vocabulary fallback.", exc)
    return JDKeywords(keywords=vocab_keywords(jd_text))


def _normalise_jd_keywords(raw: JDKeywords) -> JDKeywords:
    def norm(words: list[str]) -> list[str]:
        out: list[str] = []
        for w in words:
            n = normalize_keyword(w)
            if n and n not in out:
                out.append(n)
        return out

    return JDKeywords(keywords=norm(raw.keywords)[:25], must_have=norm(raw.must_have), nice_to_have=norm(raw.nice_to_have))


# ---------- ATS score (deterministic) ----------

def keyword_match(resume: ResumeData, keywords: list[str]) -> tuple[list[str], list[str]]:
    """Split JD keywords into (matched, missing) using resume skills + raw text.

    A keyword counts when it (or a synonym) is written in the resume, when a listed skill implies it
    (MySQL -> SQL), or, for a phrase, when all its words appear ("software development lifecycle").
    """
    skills = {normalize_keyword(s) for s in resume.skills}
    found = skills | {k for k in SKILL_VOCAB if text_contains(resume.raw_text, k)}
    implied = set().union(*(IMPLIES.get(s, set()) for s in found)) if found else set()
    matched, missing = [], []
    for kw in keywords:
        hit = kw in skills or kw in implied or text_contains(resume.raw_text, kw) or words_present(resume.raw_text, kw)
        (matched if hit else missing).append(kw)
    return matched, missing


def semantic_score(resume_text: str, jd_text: str) -> float:
    """Cosine similarity of the two embeddings, rescaled so 0.30 -> 0 and 0.85 -> 100."""
    from app.rag.embeddings import cosine, get_embedder

    emb = get_embedder()
    sim = cosine(emb.embed_documents([resume_text[:8000]])[0], emb.embed_documents([jd_text[:8000]])[0])
    return max(0.0, min(100.0, 100 * (sim - SEMANTIC_LOW) / (SEMANTIC_HIGH - SEMANTIC_LOW)))


def section_score(resume: ResumeData) -> tuple[float, list[str]]:
    """Share of the 5 required sections present; also returns the missing ones."""
    present = {
        "education": bool(resume.education), "skills": bool(resume.skills), "projects": bool(resume.projects),
        # Freshers often have no job yet: two or more projects stand in for experience.
        "experience": bool(resume.experience) or len(resume.projects) >= 2, "contact": bool(resume.email or resume.phone),
    }
    return 100 * sum(present.values()) / 5, [k for k, v in present.items() if not v]


def impact_score(resume: ResumeData) -> float:
    """Share of bullets that contain a number (a measurable result)."""
    bullets = resume.all_bullets()
    if not bullets:
        return 0.0
    share = sum(bool(re.search(r"\d", b)) for b in bullets) / len(bullets)
    return min(100.0, 100 * share / IMPACT_FULL)


def format_score(resume: ResumeData) -> tuple[float, list[str]]:
    """Start at 100 and subtract penalties; returns (score, list of issues)."""
    score, issues = 100.0, []
    if resume.page_count > 2:
        score -= 30
        issues.append(f"Resume is {resume.page_count} pages; freshers should keep it to 1 page (2 at most).")
    if not resume.email:
        score -= 20
        issues.append("No email address found.")
    if not resume.phone:
        score -= 20
        issues.append("No phone number found.")
    long_bullets = [b for b in resume.all_bullets() if len(b.split()) > LONG_BULLET_WORDS]
    if long_bullets:
        score -= min(30, 5 * len(long_bullets))
        issues.append(f"{len(long_bullets)} bullet(s) are longer than {LONG_BULLET_WORDS} words; split or trim them.")
    return max(0.0, score), issues


def compute_ats(resume: ResumeData, jd_text: str, keywords: list[str], jd_source: str | None = None) -> ATSReport:
    """The A9 formula. Every component is reported so the UI can show the breakdown."""
    soft = [k for k in keywords if k in SOFT_SKILLS]
    hard = [k for k in keywords if k not in SOFT_SKILLS]
    matched, missing = keyword_match(resume, hard)
    sec, missing_sections = section_score(resume)
    fmt, format_issues = format_score(resume)
    breakdown = {
        "keyword": round(min(100.0, 100 * len(matched) / len(hard) / KEYWORD_FULL), 1) if hard else 0.0,
        "semantic": round(semantic_score(resume.raw_text, jd_text), 1),
        "section": sec,
        "impact": round(impact_score(resume), 1),
        "format": fmt,
    }
    score = round(sum(WEIGHTS[k] * v for k, v in breakdown.items()))
    suggestions = []
    if missing:
        suggestions.append("Add these JD keywords where they are true for you: " + ", ".join(missing[:5]) + ".")
    if missing_sections:
        suggestions.append("Add missing sections: " + ", ".join(missing_sections) + ".")
    if breakdown["impact"] < 50:
        suggestions.append("Fewer than half your bullets show a measurable result; add numbers like [X%] or [N users].")
    suggestions += format_issues
    if soft:
        suggestions.append("The JD also asks for " + ", ".join(soft[:3])
                           + "; show them through a bullet (a team project, a hackathon) rather than listing the words.")
    return ATSReport(score=score, breakdown=breakdown, matched_keywords=matched, missing_keywords=missing,
                     suggestions=suggestions, jd_source=jd_source)


def weakest_bullets(resume: ResumeData, n: int = 3) -> list[str]:
    """Pick bullets to rewrite: no number, weak opening verb, or too short/long (worst first)."""
    def badness(b: str) -> int:
        words = len(b.split())
        return (2 * (not re.search(r"\d", b)) + 2 * b.lower().startswith(WEAK_VERBS)
                + (words < 8) + (words > LONG_BULLET_WORDS))

    ranked = sorted(resume.all_bullets(), key=badness, reverse=True)
    return [b for b in ranked if badness(b) > 0][:n]


# ---------- LangChain tools ----------

class ParseResumeArgs(BaseModel):
    file_path: str = Field(description="path of the uploaded PDF or DOCX resume")


@tool("parse_resume", args_schema=ParseResumeArgs)
def parse_resume(file_path: str) -> dict:
    """Parse an uploaded resume (PDF/DOCX) into structured JSON: contact, education, skills, projects,
    experience, achievements, page_count. Use this first whenever a resume file is available; then pass the same
    file path to ats_score and rewrite_bullets (the full text is not returned, to keep the conversation short)."""
    try:
        data = parse_resume_file(file_path)
        out = data.model_dump(exclude={"raw_text"})
        # The agent only needs to know contact details exist; the values stay out of the LLM conversation.
        out.update(email="[EMAIL]" if data.email else None, phone="[PHONE]" if data.phone else None)
        return {**out, "resume_path": file_path, "text_chars": len(data.raw_text)}
    except FileNotFoundError as exc:
        return tool_error(str(exc), "Ask the student to upload the resume again.")
    except ValueError as exc:
        return tool_error(str(exc), "Ask for a text-based PDF or a DOCX file.")
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Resume parsing failed: {exc}", "Check the LLM key in .env, then try again.")


class ATSArgs(BaseModel):
    resume_path: str | None = Field(default=None, description="path of the uploaded resume (preferred)")
    resume: dict | None = Field(default=None, description="ResumeData JSON, only if no path is available")
    jd_text: str = Field(description="full job description text")
    jd_source: str | None = Field(default=None, description="where the JD came from (URL or 'pasted')")


@tool("ats_score", args_schema=ATSArgs)
def ats_score(jd_text: str, resume_path: str | None = None, resume: dict | None = None,
              jd_source: str | None = None) -> dict:
    """Score a parsed resume against a job description (0-100) with a transparent breakdown
    (keyword, semantic, section, impact, format), matched/missing keywords and suggestions.
    Report these numbers as they are; never recompute the score."""
    try:
        if len(jd_text.strip()) < 30:
            return tool_error("The job description is too short to score against.", "Paste the full JD or call retrieve_jd.")
        data = load_resume(resume, resume_path)
        keywords = get_jd_keywords(jd_text).keywords
        return compute_ats(data, jd_text, keywords, jd_source).model_dump()
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"ATS scoring failed: {exc}", "Make sure the resume was parsed with parse_resume first.")


class RewriteArgs(BaseModel):
    resume_path: str | None = Field(default=None, description="path of the uploaded resume (preferred)")
    resume: dict | None = Field(default=None, description="ResumeData JSON, only if no path is available")
    target_role: str = Field(default="Software Engineer")
    keywords: list[str] = Field(default_factory=list, description="JD keywords, e.g. missing_keywords from ats_score")


@tool("rewrite_bullets", args_schema=RewriteArgs)
def rewrite_bullets(resume_path: str | None = None, resume: dict | None = None, target_role: str = "Software Engineer",
                    keywords: list[str] | None = None) -> dict:
    """Rewrite the 3 weakest resume bullets (action verb + what + how + result). Uses placeholders like [X%]
    instead of inventing numbers. Returns {"rewrites": [{original, improved, reason}]}."""
    try:
        bullets = weakest_bullets(load_resume(resume, resume_path))
        if not bullets:
            return {"rewrites": [], "note": "No weak bullets found."}
        from app.core.llm import get_llm

        out: BulletRewrites = get_llm("agent").with_structured_output(BulletRewrites).invoke(render_prompt(
            "bullet_rewrite", role=target_role, keywords=", ".join(keywords or []) or "none",
            bullets=fence(mask_pii("\n".join(f"- {b}" for b in bullets)), "bullets")))
        return out.model_dump()
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"Bullet rewriting failed: {exc}", "Check the LLM key in .env, then try again.")
