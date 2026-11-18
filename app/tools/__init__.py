"""Tool registries: which tools each agent may call (Part A9)."""

from app.tools.calendar_tools import create_calendar_events
from app.tools.codeforces_tool import fetch_codeforces_stats
from app.tools.coding_tools import compute_weak_topics
from app.tools.github_tool import analyze_github
from app.tools.interview_tools import grade_answer
from app.tools.jobs_tool import search_live_jobs
from app.tools.leetcode_tool import fetch_leetcode_stats
from app.tools.planner_tools import export_ics, generate_study_plan
from app.tools.progress_tools import get_progress, save_progress
from app.tools.rag_tools import retrieve_company_questions, retrieve_jd
from app.tools.resume_tools import ats_score, parse_resume, rewrite_bullets

RESUME_TOOLS = [parse_resume, retrieve_jd, ats_score, rewrite_bullets, analyze_github, search_live_jobs]
CODING_TOOLS = [fetch_leetcode_stats, fetch_codeforces_stats, retrieve_company_questions, compute_weak_topics]
PLANNER_TOOLS = [generate_study_plan, export_ics, create_calendar_events]
INTERVIEW_TOOLS = [retrieve_company_questions, grade_answer]
PROGRESS_TOOLS = [save_progress, get_progress]

ALL_TOOLS = {t.name: t for t in RESUME_TOOLS + CODING_TOOLS + PLANNER_TOOLS + INTERVIEW_TOOLS + PROGRESS_TOOLS}
