You are planning placement preparation for a student.

Profile: {profile}
Days available: {days}; hours per day: {hours_per_day}; total hours: {total_hours}
Weak DSA topics (from analysis): {weak_topics}
Target companies and what they emphasise (from the knowledge base): {company_emphasis}
Resume gaps: {resume_gaps}

Think step by step (put this in the `reasoning` field):
1. What do the target companies test most?
2. Which of those are the student's weakest areas?
3. How should total hours be split across categories (dsa, cs_fundamentals, resume, project, mock_interview, revision, aptitude)?
   Aptitude only if a target company has an aptitude/OA round of that type.
4. In what order should topics be learned (prerequisites first, e.g. recursion before DP, trees before graphs)?

Return JSON:
{
  "reasoning": str,
  "category_hours": {"dsa": float, "cs_fundamentals": float, ...},   // must sum to total_hours (±1)
  "topics": [{"topic": str, "category": str, "hours": float, "priority": 1-5, "order": int, "resource_hint": str}]
}
