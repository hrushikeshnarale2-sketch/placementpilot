# CLAUDE.md — PlacementPilot

> Parts A + B of PLACEMENTPILOT_MASTER_PROMPT.md. Project adjustments (solo build, 2-week deadline):
> - Solo project (no team). LLM providers: Groq (default), Gemini (fallback), Ollama (local, free).
> - Frontend: our own HTML + CSS + vanilla JS in `frontend/` (NOT Streamlit), served by FastAPI as static files, talking to the API with fetch + SSE. This overrides A6/A7/A14 and Phase 9.
> - Scope cuts for first pass: Google Calendar off (ICS only), Codeforces optional, LangSmith optional, eval reduced to ~20 RAG questions.

# PART A — MASTER CONTEXT

## A1. Your role

You are a senior AI engineer and Python developer helping a team of [3–4] engineering students build **PlacementPilot**, their Generative AI course project (worth 70 marks). The project must be technically sound, cleanly structured, fully runnable, well tested, and strong enough to showcase on a resume. Write production-quality code that students can understand and explain in a viva: clear names, docstrings, type hints, and short comments explaining *why*, not *what*.

## A2. The problem

Engineering students in India prepare for campus placements without direction. Company-specific information is scattered across GeeksforGeeks interview experiences, Glassdoor, LinkedIn posts and seniors' notes. Students do not know:

- where their resume falls short of a specific job description,
- which of their GitHub projects to highlight,
- which DSA topics they are weak in relative to what a target company asks,
- how to plan the weeks before placements,
- how they would perform in a real interview for that company.

## A3. The solution

**PlacementPilot** is a multi-agent placement-preparation assistant built with LangChain and LangGraph. One chat interface; behind it, a **supervisor agent** routes each request to a **specialist sub-agent**, each with its own **tools**. A **RAG** layer over curated interview experiences, job descriptions and CS notes grounds every company-specific answer with citations.

### Mandatory course requirements and how they are met

| Requirement | Implementation |
| --- | --- |
| Generative AI | LLM generates resume feedback, bullet rewrites, study plans, interview questions, answer evaluations, explanations |
| RAG | Hybrid retrieval (BM25 + dense vectors, fused with reciprocal rank fusion) + metadata filters + cross-encoder reranking + cited answers |
| Tool calling | 12 LangChain tools: resume parsing, ATS scoring, JD retrieval, GitHub API, LeetCode GraphQL, Codeforces API, question retrieval, study-plan generation, ICS export, Google Calendar, answer grading, progress storage |
| AI agent (recommended) | LangGraph supervisor + 5 sub-agents, shared typed state, checkpointing, human-in-the-loop interrupts |
| Frameworks (recommended) | LangChain (tools, prompts, models, documents), LangGraph (graph, routing, memory, interrupts) |

## A4. Features (functional requirements)

**F1. Onboarding / profile** — collect name, branch, graduation year, target companies and roles, placement date, hours per day available, optional GitHub / LeetCode / Codeforces handles. Store in DB. Profile is visible to every agent.

**F2. Resume Analyzer (Resume agent)**
- Upload resume as PDF or DOCX.
- Parse to structured JSON (contact, education, skills, projects, experience, achievements).
- Pick or paste a JD (retrieved from the knowledge base by company + role, or pasted text).
- Compute an ATS match score 0–100 with a transparent breakdown, list matched and missing keywords.
- Rewrite weak bullets (action verb + what + how + measurable result). Never invent metrics: use placeholders like `[X%]` for the student to fill.

**F3. GitHub Analyzer (Resume agent tool)**
- Given a username: repos, languages, stars, forks, last push date, README presence, description presence.
- Recommend the top 2–3 repos for the target role and explain why; flag missing READMEs/descriptions; suggest 1–2 project ideas that fill skill gaps found in F2.

**F4. Coding Profile Analyzer (Coding agent)**
- LeetCode: solved counts by difficulty and per topic tag.
- Codeforces: rating, max rank, unique solved problems per tag.
- Compute weak topics against the target company's question distribution (from RAG) using the formula in A9.
- Recommend topics to practise (topic names and well-known problem titles only; no copying problem statements).

**F5. Study Plan Generator (Planner agent)**
- Inputs: profile, ATS report, GitHub report, coding report, placement date, hours/day.
- Output: day-by-day plan of tasks `{date, start_time, duration_min, title, type, details, resource}` with types `dsa | cs_fundamentals | resume | project | mock_interview | revision | aptitude`.
- LLM decides the topic allocation; **Python** assigns dates/times and validates that daily totals do not exceed hours/day.
- Export to `.ics` (download) and optionally create Google Calendar events — **only after the user clicks Approve** (LangGraph interrupt).

**F6. Mock Interview Coach (Interview subgraph)**
- Modes: `technical`, `hr`, `company_specific`. User picks company, round and number of questions (default 5).
- Retrieves real questions for that company/round from RAG, asks one at a time, **pauses for the user's answer** (interrupt), grades it with a rubric, gives a model answer with citations, stores scores.
- End-of-session report: per-question scores, per-topic averages, strengths, what to revise; compares with previous sessions.

**F7. Company Q&A (plain RAG)**
- "What is Zoho's interview process?", "What DBMS questions does Deloitte ask?" → cited answer from the knowledge base; if retrieval confidence is low, say there is not enough data and give general guidance clearly labelled as general.

**F8. Progress dashboard** — ATS score history, weak topics, interview score trend, plan completion.

## A5. Non-functional requirements

- **Grounding:** every company-specific claim must cite a retrieved source `[n]`. No invented interview processes.
- **Determinism where it matters:** scores, counts, dates and arithmetic are computed in Python, never by the LLM.
- **Robustness:** every tool catches its own errors and returns `{"error": "...", "hint": "..."}` instead of raising, so the agent can explain the problem. Network calls have timeouts (10–15 s) and simple retry (2 retries, backoff).
- **Caching:** cache GitHub/LeetCode/Codeforces responses for 6 hours (SQLite or `diskcache`) to avoid rate limits during demos.
- **Loop safety:** supervisor stops after 6 hops per user turn.
- **Latency target:** < 8 s for single-agent turns on the chosen LLM.
- **Config:** all secrets and model names in `.env`, read via `pydantic-settings`. Nothing hard-coded.
- **Privacy:** resumes stored locally per user; never sent anywhere except the configured LLM.
- **Tests:** `pytest` unit tests for every tool (success, invalid input, API failure via mocks).
- **Observability:** LangSmith tracing enabled through env vars.

## A6. Tech stack

Use the latest stable versions. **Before writing code that touches a library API, check the current official docs** (APIs changed significantly in LangChain v1 / LangGraph v1). If an import from these notes fails, find the current location rather than downgrading.

| Layer | Choice | Notes |
| --- | --- | --- |
| Language | Python 3.11+ | type hints everywhere |
| LLM | Groq via `langchain-groq` (default), Gemini via `langchain-google-genai` (fallback) | model names from `.env`, e.g. `LLM_MODEL=llama-3.3-70b-versatile`; verify available models on the provider's site |
| Orchestration | `langgraph` (StateGraph, checkpointer, `interrupt`, `Command`) + `langchain` / `langchain-core` (tools, prompts, messages) | use `create_agent` from `langchain.agents` (v1) or LangGraph's prebuilt ReAct agent, whichever current docs recommend |
| Embeddings | `sentence-transformers` with `BAAI/bge-small-en-v1.5` | local, free; normalise embeddings |
| Vector store | ChromaDB (`langchain-chroma`), persisted to `data/chroma/` | metadata filters |
| Keyword search | `rank_bm25` | build in-process from the same chunks |
| Fusion | **own implementation** of reciprocal rank fusion (RRF) | ~20 lines, avoids import churn |
| Reranker | `sentence_transformers.CrossEncoder("BAAI/bge-reranker-base")` | called directly |
| Parsing | `pymupdf` (PDF), `python-docx` (DOCX) | |
| Backend | FastAPI + Uvicorn, SSE streaming | |
| Frontend | Own HTML + CSS + vanilla JS (static, served by FastAPI) | no Streamlit |
| DB | SQLite + SQLAlchemy 2.x | Postgres-ready via `DATABASE_URL` |
| Checkpointer | `langgraph-checkpoint-sqlite` (`SqliteSaver`) | `thread_id = user_id` (+ session suffix for interviews) |
| Calendar | `ics` library; Google Calendar API (`google-api-python-client`, `google-auth-oauthlib`) | Calendar optional/behind a flag |
| HTTP | `httpx` with timeouts | |
| Cache | `diskcache` | |
| Eval | `ragas`, `pandas` | |
| Tracing | LangSmith (`LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT=placementpilot`) | |
| Tests | `pytest`, `pytest-mock`, `respx` (mock httpx) | |
| Packaging | `requirements.txt`, `Dockerfile`, `Makefile` | |

## A7. Architecture

```
HTML/CSS/JS UI  ⇄  FastAPI (/chat SSE, /upload, /resume, /approve, /profile, /progress, /plan.ics)
                       │
                       ▼
            LangGraph StateGraph (SqliteSaver checkpointer)
                       │
                 ┌─ Supervisor (router LLM, structured output) ◄──────────┐
                 │        │ conditional edges on state.next_agent          │
     ┌───────────┼────────┼──────────────┬──────────────┬───────────────┐  │
     ▼           ▼        ▼              ▼              ▼               │  │
  resume      coding   interview      planner       company_qa          │  │
  agent       agent    subgraph       agent         RAG chain           │  │
     │           │        │              │              │               │  │
     └───────────┴────────┴──────────────┴──────────────┴──► back to ───┘──┘
                                                         supervisor (or END on FINISH)
Shared resources: RAG retriever · external APIs · SQLite (profiles, reports, sessions) · LLM
```

### Graph rules
- `START → supervisor`.
- `supervisor --(next_agent)--> {resume, coding, interview, planner, company_qa, FINISH→END}`.
- Every agent node → `supervisor`.
- Supervisor returns `FINISH` when the latest agent message fully answers the user's last request.
- If the user asks for a plan but `coding_report` / `ats_report` are missing **and** the needed handles/resume exist, route to those agents first; if they don't exist, the planner proceeds with what it has and says what is missing.
- `hops` resets to 0 at the start of each user turn; at 6, force `FINISH`.

## A8. State schema (`app/graph/state.py`)

```python
from typing import Annotated, Literal, Optional, TypedDict
from langgraph.graph.message import add_messages

AgentName = Literal["resume", "coding", "interview", "planner", "company_qa", "FINISH"]

class PilotState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    user_id: str
    user_profile: dict          # see A10 Profile
    resume_data: Optional[dict] # ResumeData
    ats_report: Optional[dict]  # ATSReport
    github_report: Optional[dict]
    coding_report: Optional[dict]
    study_plan: Optional[list]  # list[PlanTask]
    interview_session: Optional[dict]
    next_agent: AgentName
    route_reason: str
    hops: int
```

## A9. Tool specifications (`app/tools/`)

Every tool: LangChain `@tool` with a Pydantic args schema, a docstring written for the LLM (when to use it, what it returns), `try/except` returning `{"error", "hint"}`, and a unit test.

| # | Tool | Args | Returns | Implementation notes |
|---|---|---|---|---|
| 1 | `parse_resume` | `file_path: str` | `ResumeData` JSON | extract text (PyMuPDF/python-docx) → LLM `with_structured_output(ResumeData)`; keep `raw_text` |
| 2 | `ats_score` | `resume: ResumeData`, `jd_text: str` | `ATSReport` | see ATS formula below |
| 3 | `retrieve_jd` | `company: str`, `role: str \| None` | `{jd_text, source_url, company, role}` | retriever with filter `doc_type="jd"` |
| 4 | `analyze_github` | `username: str`, `target_role: str \| None` | `GitHubReport` | REST: `/users/{u}`, `/users/{u}/repos?per_page=100&sort=pushed`, `/repos/{o}/{r}/languages`, `/repos/{o}/{r}/readme` (404 ⇒ no README). Token from `GITHUB_TOKEN`. Score repos: `0.3*stars_norm + 0.25*recency + 0.2*has_readme + 0.25*role_language_match` |
| 5 | `fetch_leetcode_stats` | `username: str` | `{solved: {easy, medium, hard, total}, by_tag: {tag: count}}` | POST `https://leetcode.com/graphql` with query on `matchedUser { submitStatsGlobal { acSubmissionNum { difficulty count } } tagProblemCounts { advanced { tagName problemsSolved } intermediate { tagName problemsSolved } fundamental { tagName problemsSolved } } }`. Unofficial endpoint: set a browser-like `User-Agent` and `Referer: https://leetcode.com`, cache, and degrade gracefully |
| 6 | `fetch_codeforces_stats` | `handle: str` | `{rating, max_rating, rank, max_rank, total_solved, by_tag}` | official API `user.info`, `user.status`; unique accepted problems keyed by `(contestId, index)`; count `problem.tags` |
| 7 | `retrieve_company_questions` | `company: str`, `round: str \| None`, `topic: str \| None`, `k: int = 8` | list of `{question, round, topic_tags, source_url}` | retriever with filters `doc_type="experience"` |
| 8 | `generate_study_plan` | `profile`, `reports`, `start_date`, `end_date`, `hours_per_day` | `list[PlanTask]` | LLM produces `TopicAllocation` (topic → total hours, priority, order) via structured output; Python schedules into days/time slots, inserts a mock interview every 4th day and a revision day weekly, validates totals |
| 9 | `export_ics` | `plan: list[PlanTask]`, `user_id` | `{file_path}` | `ics` library, timezone `Asia/Kolkata` |
| 10 | `create_calendar_events` | `plan`, `user_id` | `{created: n, links: [...]}` | Google Calendar `events.insert`; **only reachable after interrupt approval**; behind `ENABLE_GOOGLE_CALENDAR` flag |
| 11 | `grade_answer` | `question`, `answer`, `reference_context`, `mode` | `AnswerGrade` | LLM-as-judge with rubric (Part D6), structured output, temperature 0 |
| 12 | `save_progress` / `get_progress` | `user_id`, payload | stored record / history | SQLAlchemy |

### ATS score formula (deterministic, explainable)

```
keyword_score   = 100 * |matched_keywords| / |jd_keywords|          (weight 0.40)
semantic_score  = 100 * cosine(embed(resume_text), embed(jd_text))   (weight 0.25, rescale 0.3→0, 0.85→100, clip)
section_score   = 100 * present_required_sections / 5               (weight 0.15)  # education, skills, projects, experience, contact
impact_score    = 100 * bullets_with_numbers / total_bullets         (weight 0.10)
format_score    = penalties for length > 2 pages, missing email/phone, very long bullets (weight 0.10)
ats_score = round(weighted sum)
```
- `jd_keywords`: LLM extracts up to 25 skills/tools/keywords from the JD (structured output), lower-cased and normalised with a synonym map (`js→javascript`, `ml→machine learning`, `postgres→postgresql`, …).
- Matching: exact or synonym match against resume skills + raw text.
- Report every component so the UI can show the breakdown.

### Weak-topic formula (coding agent)

```
company_freq(t)    = share of retrieved company questions tagged with topic t   (0..1)
solved_norm(t)     = min(solved_in_tag(t) / BENCHMARK, 1)   with BENCHMARK = 30  (configurable)
weakness(t)        = company_freq(t) * (1 - solved_norm(t))
```
A topic is "weak" when the company asks it often and the student has solved few problems in it.
Return the top 5 topics by `weakness`, each with `company_freq`, `solved`, and a one-line reason. Map LeetCode/Codeforces tag names to a canonical topic list (`app/core/topics.py`): arrays, strings, hashing, two pointers, sliding window, stack/queue, linked list, trees, BST, heaps, graphs, BFS/DFS, shortest path, union find, greedy, binary search, recursion/backtracking, dynamic programming, bit manipulation, math, sorting, tries, segment tree, SQL, OOPs, OS, DBMS, CN.

## A10. Data models (`app/core/schemas.py`, Pydantic v2)

```python
class Profile(BaseModel):
    user_id: str; name: str; branch: str; grad_year: int
    target_companies: list[str]; target_roles: list[str]
    placement_date: date; hours_per_day: float = 3.0
    github_username: str | None = None
    leetcode_username: str | None = None
    codeforces_handle: str | None = None

class Project(BaseModel):
    name: str; tech_stack: list[str]; bullets: list[str]; link: str | None = None

class Experience(BaseModel):
    title: str; organization: str; duration: str | None; bullets: list[str]

class ResumeData(BaseModel):
    name: str | None; email: str | None; phone: str | None
    links: list[str] = []
    education: list[str] = []
    skills: list[str] = []
    projects: list[Project] = []
    experience: list[Experience] = []
    achievements: list[str] = []
    raw_text: str
    page_count: int

class ATSReport(BaseModel):
    score: int
    breakdown: dict[str, float]          # keyword, semantic, section, impact, format
    matched_keywords: list[str]
    missing_keywords: list[str]
    suggestions: list[str]
    rewritten_bullets: list[dict]        # {original, improved, reason}
    jd_source: str | None

class GitHubReport(BaseModel):
    username: str; public_repos: int; top_languages: dict[str, float]
    recommended_repos: list[dict]        # {name, url, why, stars, last_push}
    warnings: list[str]; project_ideas: list[str]

class WeakTopic(BaseModel):
    topic: str; company_freq: float; solved: int; weakness: float; reason: str

class CodingReport(BaseModel):
    leetcode: dict | None; codeforces: dict | None
    weak_topics: list[WeakTopic]; strong_topics: list[str]
    target_company: str | None; recommendations: list[str]

class PlanTask(BaseModel):
    date: date; start_time: time; duration_min: int
    title: str; type: Literal["dsa","cs_fundamentals","resume","project","mock_interview","revision","aptitude"]
    details: str; resource: str | None = None; done: bool = False

class AnswerGrade(BaseModel):
    reasoning: str                      # judge's step-by-step analysis (shown collapsed in UI)
    correctness: int                    # 1-5
    depth: int                          # 1-5
    clarity: int                        # 1-5
    structure: int                      # 1-5 (STAR for HR)
    overall: float                      # Python computes mean, not the LLM
    strengths: list[str]; improvements: list[str]
    model_answer: str; citations: list[str]

class Route(BaseModel):
    reasoning: str                      # short chain-of-thought for routing
    next_agent: AgentName
```

## A11. Database tables (`app/db/models.py`)

`users(id, name, created_at)`, `profiles(user_id PK/FK, json)`, `resumes(id, user_id, file_path, parsed_json, uploaded_at)`, `reports(id, user_id, kind[ats|github|coding], json, created_at)`, `plans(id, user_id, json, created_at, approved)`, `interview_sessions(id, user_id, company, round, mode, started_at, ended_at, summary_json)`, `interview_answers(id, session_id, question, answer, grade_json, created_at)`.

## A12. RAG design (`app/rag/`)

**Collections / doc types:** `experience`, `jd`, `cs_notes`, `dsa`, `hr`.

**Source format:** Markdown files with YAML front-matter (templates in Part E) under `data/raw/<doc_type>/`.

**Chunk metadata:** `doc_type, company, role, round, topic_tags (comma-joined string for Chroma), year, source_url, title, chunk_id`.

**Ingestion (`ingest.py`, CLI: `python -m app.rag.ingest --rebuild`)**
1. Load files, parse front-matter (`python-frontmatter`), normalise company names via `data/company_aliases.json`.
2. Chunk:
   - `experience`: split on `## ` round headings → one chunk per round (prefix chunk text with `Company: X | Role: Y | Round: Z` for better retrieval).
   - others: recursive splitter ~500 tokens, 60 overlap, header-aware.
3. Auto-tag `topic_tags` with the LLM when missing (batch, cached).
4. Embed with bge-small (prefix queries with `"Represent this sentence for searching relevant passages: "` as bge recommends).
5. Upsert into Chroma; save all chunks to `data/chunks.jsonl` for BM25.
6. Print stats: files, chunks per doc_type, companies covered.

**Retrieval (`retriever.py`)** — `HybridRetriever.search(query, filters, k=5) -> list[RetrievedChunk]`
1. Query rewrite + filter extraction (Part D8) → standalone query, `{company, round, topic, doc_type}`.
2. Dense search top 20 with Chroma `where` filter; BM25 top 20 over the same filtered subset.
3. RRF fusion: `score(d) = Σ 1/(60 + rank_i(d))`.
4. Cross-encoder rerank top 20 → keep top `k`; attach `rerank_score`.
5. If best `rerank_score` < `RAG_MIN_SCORE` (tune on the test set; start at 0.0 for bge-reranker logits / 0.3 if sigmoid-normalised) → flag `low_confidence=True`.
6. If a company filter returns nothing, retry once without `round`/`topic`, then without company (flag `fallback_used`).

**Answering (`chains.py`)** — Part D7 prompt; numbered context blocks `[1]..[k]`; output must use `[n]` markers; return `{answer, citations: [{n, title, source_url}], low_confidence}`.

## A13. API (`app/api/main.py`)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/profile` | create/update profile |
| GET | `/profile/{user_id}` | read profile |
| POST | `/upload/resume` | multipart upload, saves to `data/uploads/{user_id}/`, returns `file_path` |
| POST | `/chat` | body `{user_id, message, thread_id?}` → SSE stream of events: `token`, `agent` (which agent is active), `tool` (tool name + status), `interrupt` (payload), `final` |
| POST | `/resume_graph` | body `{user_id, thread_id, value}` → resumes an interrupted graph with `Command(resume=value)`; streams like `/chat` |
| GET | `/progress/{user_id}` | reports, plan, interview history for dashboard |
| GET | `/plan/{user_id}.ics` | download latest plan |
| GET | `/health` | ok |

## A14. Frontend (`frontend/`)

Static multipage site (HTML + CSS + JS, no framework):
- **Home / Onboarding** — profile form.
- **Chat** — main chat with streaming; shows an "agent badge" (which agent is working) and tool-call status chips; renders citations as expandable sources; renders interrupt payloads as UI (plan preview table + Approve / Edit / Reject buttons; interview question + answer box).
- **Resume** — upload, choose company/role or paste JD, show score gauge, breakdown bars, missing keywords, before/after bullets.
- **Plan** — calendar/table view, mark tasks done, download `.ics`.
- **Interview** — start session (company, round, mode, n), question cards, per-answer feedback, final report.
- **Progress** — charts: ATS history, weak topics, interview score trend.

## A15. Folder structure

```
placementpilot/
├── app/
│   ├── core/            config.py, schemas.py, topics.py, llm.py (model factory), cache.py, logging.py
│   ├── prompts/         supervisor.md, resume_agent.md, coding_agent.md, planner_agent.md,
│   │                    interview_agent.md, grader.md, rag_answer.md, query_rewrite.md,
│   │                    resume_parser.md, jd_keywords.md, topic_allocation.md
│   ├── rag/             ingest.py, retriever.py, rrf.py, reranker.py, chains.py
│   ├── tools/           resume_tools.py, github_tool.py, leetcode_tool.py, codeforces_tool.py,
│   │                    rag_tools.py, planner_tools.py, calendar_tools.py, interview_tools.py,
│   │                    progress_tools.py, __init__.py (tool registries per agent)
│   ├── graph/           state.py, supervisor.py, builder.py,
│   │                    agents/{resume_agent,coding_agent,planner_agent,company_qa}.py,
│   │                    agents/interview_graph.py
│   ├── db/              base.py, models.py, crud.py
│   └── api/             main.py, routes/, sse.py
├── frontend/            Home.py, pages/{1_Chat,2_Resume,3_Plan,4_Interview,5_Progress}.py, api_client.py
├── data/                raw/{experience,jd,cs_notes,dsa,hr}/, company_aliases.json, uploads/, chroma/, chunks.jsonl
├── eval/                rag_testset.jsonl, routing_tests.jsonl, run_ragas.py, run_routing_eval.py,
│                        run_retrieval_ablation.py, results/
├── tests/               test_*.py per tool + test_retriever.py + test_graph.py
├── scripts/             seed_demo_user.py, smoke_test.py
├── .env.example  requirements.txt  Dockerfile  Makefile  README.md  CLAUDE.md
```

## A16. Coding standards

- Small modules, single responsibility; functions ≤ ~50 lines.
- Type hints + docstrings on every public function. Pydantic for all structured data crossing boundaries.
- Prompts live in `app/prompts/*.md` and are loaded by name; never inline long prompts in code.
- One LLM factory `get_llm(purpose: Literal["router","agent","judge","cheap"])` so models can be swapped per purpose.
- `temperature=0` for router, judge, parser, keyword extraction; `0.3` for rewriting and plans.
- Logging via `logging` with module loggers; no `print` in app code.
- No secrets in code or git. `.env` in `.gitignore`.
- Conventional commits: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`.

## A17. Definition of done (whole project)

- `make setup && make ingest && make api` and `make ui` start everything from a fresh clone with only `.env` filled.
- Full demo flow works: onboarding → resume score → GitHub + LeetCode analysis → weak topics vs company → plan → approve → `.ics` download → 3-question mock interview → report → progress page.
- `pytest` passes; `eval/` scripts produce a results table in `eval/results/summary.md`.
- README has: problem, features, architecture diagram, LangGraph diagram (exported via `graph.get_graph().draw_mermaid()`), setup, screenshots/GIF, evaluation results, limitations, team.

---

# PART B — REASONING PROTOCOL (how you must work)

Follow this protocol for **every** phase and every non-trivial change. Think step by step; show your reasoning in the plan, then write code.

### B1. Before writing code — think and plan
1. **Restate the goal** of the current phase in 2–3 sentences.
2. **List what already exists** in the repo that this phase depends on (read the files; do not assume).
3. **Break the work into numbered steps**, each producing a testable result.
4. **Identify risks and unknowns** (library API changes, rate limits, data format). For each library you will call, check the current official documentation for the exact import paths and signatures; note what you verified.
5. **Decide the design** and justify each key choice in one line (why this approach over the obvious alternative).
6. Show me this plan, then proceed unless I say stop.

### B2. While writing code
- Implement one step at a time; after each step, run it (or its test) before moving on.
- Prefer simple, explicit code a student can explain in a viva over clever abstractions.
- When a choice depends on information you don't have (e.g. my API key type, my OS), make the most reasonable assumption, state it, and keep going.

### B3. After writing code — verify
1. Run the phase's acceptance tests and show the output.
2. **Self-review checklist:** errors handled? timeouts set? secrets in env? types and docstrings present? prompt files used instead of inline strings? tests added? anything duplicated?
3. If a test fails, reason about the root cause before changing code: state the hypothesis, the evidence, then the fix. Do not paper over failures (no blanket `try/except: pass`, no deleting tests).
4. Summarise: files created/changed, how to run, what's left, and any assumption I must confirm.
5. Suggest the commit message.

### B4. Rules
- Never fabricate API responses, endpoints, or library functions. If unsure whether something exists, check the docs or write a minimal probe script.
- Never invent data for the knowledge base pretending it is real interview data; for development, generate clearly-marked synthetic samples in `data/raw/_samples/` with `source_url: synthetic`.
- Keep the course requirements (A3) visible in every design decision: RAG, tool calling, agents.
- If a phase prompt conflicts with Part A, Part A wins unless I explicitly override it.

---

