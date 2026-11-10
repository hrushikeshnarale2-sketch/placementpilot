Rewrite the student's latest message into a standalone search query for PlacementPilot's knowledge base, and extract filters.

Conversation (latest last):
{history}

Known target companies: {target_companies}
Known companies in the knowledge base: {known_companies}

The knowledge base has five kinds of documents (doc_type):
- experience: real interview experiences per company and round. Use for "what does <company> ask", interview process, rounds.
- jd: job descriptions. Use only when the student asks about a job description or required skills for a role.
- cs_notes: Q&A notes on OS, DBMS, SQL, computer networks, OOP, Java/C++/Python, system design.
  Use for concept questions with no company: "explain X", "difference between X and Y", "how does X work", SQL queries.
- dsa: DSA patterns (sliding window, DP, graphs, ...). Use for how to approach or recognise a problem type, templates, practice problems.
- hr: HR and behavioural answer guides. Use for "how should I answer ...", tell me about yourself, STAR, strengths, group discussion.

Return JSON:
{
  "query": "standalone query with the company and topic in words",
  "company": "canonical company name from the known list, or null",
  "round": "oa | technical | hr | managerial | group_discussion | null",
  "topic": "canonical topic from this list or null: {topics}",
  "doc_type": "experience | jd | cs_notes | dsa | hr | null"
}
Rules: resolve pronouns ("they", "that company") from the conversation; map aliases to canonical names.
Set company only when the student names one or clearly refers to one. Use null for anything you are unsure of;
a missing filter is better than a wrong one.
