Rewrite the student's latest message into a standalone search query for an interview-experience knowledge base, and extract filters.

Conversation (latest last):
{history}

Known target companies: {target_companies}
Known companies in the knowledge base: {known_companies}

Return JSON:
{
  "query": "standalone query including the company and topic in words",
  "company": "canonical company name from the known list, or null",
  "round": "oa | technical | hr | managerial | group_discussion | null",
  "topic": "canonical topic from this list or null: {topics}",
  "doc_type": "experience | jd | cs_notes | dsa | hr | null"
}
Rules: resolve pronouns ("they", "that company") from the conversation; map aliases to canonical names; use null when unsure.
