"""Fast path for the Resume page's "Score" button: a fixed pipeline instead of a ReAct loop.

The page always asks for the same thing (parse -> JD -> ATS score -> rewrite weak bullets), so letting the
LLM decide each tool call one round trip at a time only adds latency. Here Python runs the same tool
functions directly, with the two independent LLM calls (JD keywords and bullet rewrites) in parallel,
and the reply is assembled from the numbers. Free-form resume questions in Chat still use the agent.
"""

from concurrent.futures import ThreadPoolExecutor

from langchain_core.messages import AIMessage

from app.core.logging import get_logger
from app.graph.agents.persist import save_report
from app.graph.state import PilotState
from app.tools.rag_tools import find_jd
from app.tools.resume_tools import compute_ats, get_jd_keywords, parse_resume_file, rewrite_bullets

log = get_logger(__name__)


def _reply(text: str) -> dict:
    return {"messages": [AIMessage(content=text, name="resume", additional_kwargs={"tools_called": []})]}


def _get_jd(action: dict, profile: dict) -> dict:
    """The pasted JD, or the company's stored one (generic posting for the role as a fallback)."""
    if (action.get("jd_text") or "").strip():
        return {"jd_text": action["jd_text"], "source_url": "pasted", "note": ""}
    companies = profile.get("target_companies") or [None]
    roles = profile.get("target_roles") or ["Software Engineer"]
    return find_jd(action.get("company") or companies[0], action.get("role") or roles[0])


def quick_ats(state: PilotState, action: dict) -> dict:
    """Score the latest resume against the chosen JD and rewrite the weakest bullets."""
    path = state.get("resume_path")
    if not path:
        return _reply("Upload your resume (PDF or DOCX) first, then press Score again.")
    profile = state.get("user_profile") or {}
    role = action.get("role") or (profile.get("target_roles") or ["Software Engineer"])[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        resume_f, jd_f = pool.submit(parse_resume_file, path), pool.submit(_get_jd, action, profile)
        try:
            resume = resume_f.result()
        except Exception as exc:  # noqa: BLE001
            return _reply(f"I couldn't read your resume ({exc}). Try uploading a text-based PDF or a DOCX file.")
        jd = jd_f.result()
        if "error" in jd:
            return _reply(f"{jd['error']} {jd.get('hint', '')}".strip())
        keywords_f = pool.submit(get_jd_keywords, jd["jd_text"])
        rewrite_f = pool.submit(rewrite_bullets.func, None, resume.model_dump(), role, [])
        keywords = keywords_f.result().keywords
        rewrites = rewrite_f.result().get("rewrites", [])
    report = compute_ats(resume, jd["jd_text"], keywords, jd.get("source_url")).model_dump()
    report["rewritten_bullets"] = rewrites
    save_report(state, "ats", report)
    return {**_reply(summary(report, jd)), "resume_data": resume.model_dump(), "ats_report": report}


def summary(report: dict, jd: dict) -> str:
    """The coach's notes, written from the computed numbers (no LLM, so nothing can drift from the score)."""
    b = report["breakdown"]
    rows = "\n".join(f"| {k.title()} | {v:.0f} |" for k, v in b.items())
    parts = [f"**ATS score: {report['score']}/100**", f"| Part | Score |\n|---|---|\n{rows}"]
    if jd.get("note"):
        parts.append(jd["note"])
    if report["missing_keywords"]:
        parts.append("**Missing keywords** (add them only where they're true for you): "
                     + ", ".join(report["missing_keywords"][:8]) + ".")
    if report["rewritten_bullets"]:
        parts.append("**Stronger bullets** (replace the [placeholders] with your real numbers):\n" + "\n".join(
            f"- Before: {r['original']}\n  After: {r['improved']}" for r in report["rewritten_bullets"]))
    if report["suggestions"]:
        parts.append("**Next steps:**\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(report["suggestions"][:3], 1)))
    return "\n\n".join(parts)
