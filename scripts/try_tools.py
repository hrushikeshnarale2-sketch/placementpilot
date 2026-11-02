"""Run each tool once against the real APIs, using handles from .env or the command line.

    python scripts/try_tools.py --github octocat --leetcode <user> --codeforces <handle> --company Amazon
Anything not given is skipped. Needs the index (make ingest) for the RAG tools and a GROQ key for LLM tools.
"""

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging import setup_logging  # noqa: E402
from app.tools import ALL_TOOLS  # noqa: E402


def show(name: str, args: dict) -> dict:
    print(f"\n=== {name}({', '.join(args)})")
    out = ALL_TOOLS[name].invoke(args)
    text = json.dumps(out, indent=2, default=str, ensure_ascii=False)
    print(text[:1500] + ("\n... (truncated)" if len(text) > 1500 else ""))
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--github")
    p.add_argument("--leetcode")
    p.add_argument("--codeforces")
    p.add_argument("--company", default="Amazon")
    p.add_argument("--resume", help="path to a PDF/DOCX resume")
    a = p.parse_args()
    setup_logging()

    if a.github:
        show("analyze_github", {"username": a.github, "target_role": "SDE"})
    if a.leetcode:
        show("fetch_leetcode_stats", {"username": a.leetcode})
    if a.codeforces:
        show("fetch_codeforces_stats", {"handle": a.codeforces})
    show("retrieve_company_questions", {"company": a.company, "k": 3})
    jd = show("retrieve_jd", {"company": a.company})
    if a.leetcode or a.codeforces:
        show("compute_weak_topics", {"company": a.company, "leetcode_username": a.leetcode, "codeforces_handle": a.codeforces})
    if a.resume:
        resume = show("parse_resume", {"file_path": a.resume})
        if "error" not in resume and "error" not in jd:
            show("ats_score", {"resume": resume, "jd_text": jd["jd_text"], "jd_source": jd["source_url"]})
    start = date.today() + timedelta(days=1)
    plan = show("generate_study_plan", {"profile": {"target_companies": [a.company]}, "start_date": start,
                                        "end_date": start + timedelta(days=13), "hours_per_day": 3})
    if "plan" in plan:
        show("export_ics", {"plan": plan["plan"], "user_id": "try_tools"})
    show("grade_answer", {"question": "What is the difference between a process and a thread?",
                          "answer": "A process has its own memory; threads share the memory of their process."})


if __name__ == "__main__":
    main()
