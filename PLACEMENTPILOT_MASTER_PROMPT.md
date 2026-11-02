# PlacementPilot — Master Build Prompt

> **How to use this file**
>
> 1. Create an empty repo called `placementpilot` and save this file in its root.
> 2. Give **Part A (Master Context)** and **Part B (Reasoning Protocol)** to your coding assistant once, at the start.
>    - Claude Code: save Parts A + B as `CLAUDE.md` in the repo root (it is read automatically).
>    - Cursor: save Parts A + B as `.cursor/rules/project.mdc` or paste them as the first message.
>    - ChatGPT / Gemini / any chat: paste Parts A + B as the first message.
> 3. Then send the **Part C phase prompts one at a time, in order**. Do not paste all phases at once. Finish, test and commit each phase before starting the next.
> 4. **Part D** contains the prompts the app itself sends to the LLM (supervisor, agents, grader, planner, RAG answerer). The coding assistant must copy them into `app/prompts/` exactly.
> 5. **Part E** has data templates, **Part F** has evaluation files, **Part G** has fix-it prompts for when something breaks.
>
> Replace anything in `[square brackets]` with your own details.

---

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
| Frontend | Streamlit (multipage) | optional later: React |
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
Streamlit UI  ⇄  FastAPI (/chat SSE, /upload, /resume, /approve, /profile, /progress, /plan.ics)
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

Streamlit multipage app:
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

# PART C — PHASE PROMPTS (send one at a time)

> Each phase: follow Part B. Each ends with acceptance criteria you must demonstrate.

## Phase 0 — Project skeleton and configuration

```
Phase 0: Set up the project skeleton for PlacementPilot exactly as in Part A15.

Do:
1. Create the folder structure with empty __init__.py files where needed.
2. requirements.txt with the libraries from A6 (no pinned versions older than current stable; pin major versions only).
3. .env.example with: LLM_PROVIDER, LLM_MODEL, LLM_MODEL_ROUTER, LLM_MODEL_JUDGE, GROQ_API_KEY, GOOGLE_API_KEY,
   GITHUB_TOKEN, LANGSMITH_TRACING, LANGSMITH_API_KEY, LANGSMITH_PROJECT, DATABASE_URL, CHROMA_DIR,
   EMBEDDING_MODEL, RERANKER_MODEL, RAG_MIN_SCORE, ENABLE_GOOGLE_CALENDAR, GOOGLE_CLIENT_SECRETS_FILE, TIMEZONE=Asia/Kolkata.
4. app/core/config.py using pydantic-settings; app/core/llm.py with get_llm(purpose) supporting groq and gemini.
5. app/core/logging.py, app/core/cache.py (diskcache wrapper with a @cached(ttl) decorator).
6. Makefile targets: setup, ingest, api, ui, test, eval, lint, docker.
7. .gitignore (env, data/uploads, data/chroma, caches, __pycache__).
8. scripts/smoke_test.py that loads config, calls get_llm("cheap") with "Say OK", and prints the reply.
9. A minimal README with project title and setup steps (will be expanded in Phase 10).

Acceptance:
- `make setup` installs cleanly.
- `python scripts/smoke_test.py` prints the LLM's reply.
- `pytest` runs (0 tests is fine).
```

## Phase 1 — Data templates and sample knowledge base

```
Phase 1: Prepare the knowledge-base format and a development dataset.

Do:
1. Create the Markdown + YAML front-matter templates from Part E in data/raw/_templates/.
2. Create data/company_aliases.json (e.g. "tcs" → "TCS", "tata consultancy services" → "TCS", "amazon india" → "Amazon").
3. Generate CLEARLY SYNTHETIC sample files in data/raw/_samples/ (source_url: synthetic) so we can build the pipeline
   before real data is ready: 8 companies (TCS, Infosys, Wipro, Accenture, Amazon, Microsoft, Zoho, Goldman Sachs),
   3 experiences each with realistic round structure, 1 JD each, 5 cs_notes files (OS, DBMS, CN, OOPs, SQL),
   6 dsa pattern files, 1 hr file with 20 Q&A. Use typical, publicly-known style of rounds; do not claim these are real.
4. app/core/topics.py with the canonical topic list and tag-mapping dictionaries for LeetCode and Codeforces tags.
5. scripts/validate_data.py that checks every file has required front-matter fields and valid values; prints a coverage table.

Acceptance:
- `python scripts/validate_data.py` passes and prints companies × doc_type coverage.
Note: the team will replace samples with real curated data from data/raw/<doc_type>/ later; ingestion must read both folders,
with a flag --exclude-samples.
```

## Phase 2 — RAG ingestion

```
Phase 2: Build the ingestion pipeline (Part A12, ingestion steps 1–6).

Do:
1. app/rag/ingest.py with load → normalise → chunk (round-aware for experiences) → auto-tag (cached LLM call) → embed → upsert.
2. Persist Chroma to CHROMA_DIR and all chunks to data/chunks.jsonl.
3. CLI flags: --rebuild, --exclude-samples, --doc-type.
4. Print stats at the end.
5. tests/test_ingest.py: chunking of an experience file yields one chunk per round with correct metadata.

Acceptance:
- `make ingest` builds the index and prints stats.
- Re-running without --rebuild does not duplicate chunks (deterministic chunk_id = hash(path + chunk index)).
```

## Phase 3 — Hybrid retrieval, reranking and Company Q&A chain

```
Phase 3: Build retrieval and the cited-answer chain (Part A12 retrieval + answering; prompts D7, D8).

Do:
1. app/rag/rrf.py — reciprocal rank fusion (k=60) with unit tests.
2. app/rag/reranker.py — CrossEncoder wrapper, lazy-loaded singleton, batch scoring.
3. app/rag/retriever.py — HybridRetriever.search(query, filters, k) with dense + BM25 on the filtered subset, RRF, rerank,
   low_confidence flag, and the fallback cascade. Also a mode parameter: "dense", "hybrid", "hybrid_rerank" (needed for the ablation).
4. app/rag/chains.py — rewrite_query() (D8, structured output) and answer_with_citations() (D7).
5. scripts/ask.py — CLI: `python scripts/ask.py "What is Amazon's SDE interview process?"` prints answer + sources.

Acceptance:
- tests/test_retriever.py: a company filter only returns that company's chunks; BM25 finds an exact rare term.
- scripts/ask.py returns an answer with [n] citations; asking about an unknown company returns the low-confidence message.
```

## Phase 4 — Tools

```
Phase 4: Implement all tools from Part A9 with schemas from A10.

Do, in this order, testing each before the next:
1. resume_tools.py: parse_resume (D9 prompt), extract_jd_keywords (D10), ats_score (exact formula in A9; return breakdown),
   rewrite_bullets (part of resume agent prompt D2 or a small helper prompt).
2. rag_tools.py: retrieve_jd, retrieve_company_questions (wrap HybridRetriever).
3. github_tool.py: analyze_github with caching, token header, repo scoring formula.
4. leetcode_tool.py: fetch_leetcode_stats with the GraphQL query, headers, caching, graceful failure.
5. codeforces_tool.py: fetch_codeforces_stats.
6. app/core/weakness.py: compute_weak_topics(company_questions, leetcode, codeforces) using the A9 formula and topic mapping.
7. planner_tools.py: generate_study_plan (LLM TopicAllocation via D11, then Python scheduler) and export_ics.
8. calendar_tools.py: create_calendar_events behind ENABLE_GOOGLE_CALENDAR; OAuth token stored in data/tokens/{user_id}.json.
9. interview_tools.py: grade_answer (D6), Python computes `overall` as the mean of the four scores.
10. progress_tools.py: save_progress, get_progress.
11. app/tools/__init__.py: RESUME_TOOLS, CODING_TOOLS, PLANNER_TOOLS, INTERVIEW_TOOLS lists.

Tests: tests/test_<tool>.py for each — success with mocked HTTP (respx) / mocked LLM, invalid input, API failure.
Include a fixture resume PDF generated in tests/fixtures/ (create it with reportlab or a tiny docx).

Acceptance:
- `pytest -q` all green.
- scripts/try_tools.py runs each tool once against real APIs with handles from .env (skip any not configured) and prints results.
```

## Phase 5 — Database layer

```
Phase 5: Implement the SQLAlchemy models (A11) and CRUD helpers; wire save/get_progress to them.

Acceptance:
- tests/test_db.py creates a user, profile, report, plan and interview session in a temp SQLite DB and reads them back.
- scripts/seed_demo_user.py creates a demo profile (target: Amazon SDE, placement date 45 days from today, 3 h/day).
```

## Phase 6 — LangGraph: supervisor and sub-agents

```
Phase 6: Build the agent graph (A7, A8) with prompts D1–D5.

Do:
1. graph/state.py (A8).
2. graph/supervisor.py: supervisor_node using get_llm("router").with_structured_output(Route) and prompt D1;
   build a compact state_summary (which reports exist, profile essentials, last user message); enforce hop limit;
   reset hops at each new human message.
3. graph/agents/*: each sub-agent is a tool-calling ReAct agent built with the current recommended LangChain/LangGraph API,
   with its own system prompt (D2–D5) and tool list. Each agent node:
     - injects profile + relevant reports into its system prompt,
     - runs the agent,
     - writes structured results back into state (e.g. ats_report) by reading tool outputs,
     - appends ONE final AIMessage for the user, tagged with name=<agent>.
4. company_qa node: rewrite → retrieve → answer_with_citations (no ReAct needed).
5. graph/builder.py: StateGraph with nodes, conditional edges, SqliteSaver checkpointer; `build_graph()` function.
6. scripts/chat_cli.py: terminal chat loop against the graph (thread_id = demo user id), printing which agent ran and which tools were called.
7. Export the graph diagram: scripts/draw_graph.py → docs/graph.mmd and docs/graph.png (if possible).

Acceptance (show transcripts):
- "What is Zoho's interview process?" → company_qa, cited answer.
- "Analyse my LeetCode and tell me what to work on for Amazon" → coding agent → weak topics.
- "Score my resume at data/uploads/demo/resume.pdf for Amazon SDE" → resume agent → ATS report.
- "Analyse everything and make me a 30-day plan" → supervisor chains resume/coding agents before planner (inspect hops).
- Hop limit works (unit test with a fake router that always returns the same agent).
```

## Phase 7 — Human-in-the-loop: plan approval and interview subgraph

```
Phase 7: Add interrupts.

Do:
1. Planner: after generate_study_plan, call interrupt({"type": "plan_approval", "plan": [...], "summary": "..."}).
   Resume values: {"action": "approve"} → export_ics (+ calendar if enabled); {"action": "edit", "instructions": "..."} → regenerate;
   {"action": "reject"} → acknowledge and stop.
2. Interview subgraph (graph/agents/interview_graph.py) with nodes:
   setup (company, round, mode, n) → fetch_questions (retrieve_company_questions; if fewer than n, generate the rest with D5
   and mark them "generated") → ask (interrupt({"type":"interview_question", ...})) → grade (grade_answer) → feedback
   → loop until n → summarise (per-topic averages, strengths, revise list, comparison with previous sessions) → save_progress.
3. Update scripts/chat_cli.py to handle interrupts (prompt the user in the terminal, resume with Command(resume=...)).

Acceptance:
- A 3-question interview runs end-to-end in the CLI, survives restarting the script mid-session (checkpointer), and saves results.
- Plan approval → .ics file created in data/exports/.
```

## Phase 8 — FastAPI backend

```
Phase 8: Implement the API in A13.

Do:
1. Streaming /chat and /resume_graph using graph.astream(..., stream_mode=["messages","updates"]) (check current docs for the
   exact streaming API and event shapes) converted into SSE events: token, agent, tool, interrupt, final, error.
2. Upload endpoint with file type/size validation (PDF/DOCX, ≤ 5 MB).
3. Profile, progress, plan.ics, health endpoints.
4. CORS for the Streamlit origin.
5. tests/test_api.py with FastAPI TestClient (mock the graph for /chat).

Acceptance:
- `make api` runs; `curl -N` on /chat shows streamed events; /docs lists all endpoints.
```

## Phase 9 — Streamlit frontend

```
Phase 9: Build the Streamlit app in A14 using frontend/api_client.py to call the API (SSE client with httpx).

Requirements:
- Clean, consistent look: page config, sidebar with profile summary and navigation, st.status for agent/tool progress,
  expanders for citations and the grader's reasoning, metric cards and charts (plotly or altair) on Resume and Progress pages.
- Chat page renders interrupts as interactive widgets (plan table + Approve/Edit/Reject; interview question + text area + Submit).
- Session state keeps user_id and thread_id; "New conversation" button.
- Graceful errors (API down, tool error) shown as friendly messages.

Acceptance:
- Full demo flow (A17) works in the browser. Provide a checklist of what you manually verified.
```

## Phase 10 — Evaluation, Docker, README

```
Phase 10: Evaluation, packaging and documentation.

Do:
1. eval/run_ragas.py: for each item in eval/rag_testset.jsonl, run the RAG chain, collect answer + contexts, compute
   faithfulness, answer_relevancy, context_precision, context_recall with RAGAS (check the current RAGAS API; configure it to
   use our LLM and embeddings). Save CSV + summary.
2. eval/run_retrieval_ablation.py: hit-rate@5 and MRR for modes dense / hybrid / hybrid_rerank using the expected source in the test set.
3. eval/run_routing_eval.py: for each prompt in eval/routing_tests.jsonl, run only the supervisor (and optionally the first agent) and
   compare next_agent and first tool called with expectations; print accuracy and a confusion matrix.
4. eval/results/summary.md: one table with all metrics + date + model names.
5. Dockerfile (single image running API; Streamlit via separate command or supervisord) and docker-compose.yml (api + ui).
6. README.md: problem, features, architecture diagram (Mermaid), LangGraph diagram, tech stack, setup, usage, evaluation results table,
   screenshots placeholders, limitations, future work, team, acknowledgements. Write it to impress a recruiter skimming for 60 seconds.

Acceptance:
- `make eval` produces eval/results/summary.md.
- `docker compose up` runs the app.
```

## Phase 11 (optional polish, if time allows)

```
Pick from: voice answers in mock interviews (Whisper / faster-whisper), resume PDF export of improved bullets,
admin page for the placement cell to upload their own archive (re-ingest on upload), LangGraph long-term memory store for
user preferences, React frontend, Hugging Face Spaces deployment. Plan first (Part B), then implement one at a time.
```

---

# PART D — IN-APP PROMPTS (copy each into `app/prompts/<name>.md`)

These prompts use structured outputs and explicit step-by-step reasoning. Where a `reasoning` field exists, the model writes its analysis there **before** the decision fields; the UI shows it collapsed, and it is useful in the viva to explain the agent's behaviour.

## D1. `supervisor.md`

```
You are the Supervisor of PlacementPilot, an AI placement-preparation assistant for engineering students.
Your only job is to decide which specialist agent should act next, or FINISH.

Agents:
- resume: parse/score a resume against a job description (ATS), rewrite bullets, analyse a GitHub profile, suggest projects.
- coding: analyse LeetCode / Codeforces profiles, find weak DSA topics relative to a target company, recommend topics.
- interview: run a mock interview (technical, HR, or company-specific) and grade answers.
- planner: create or modify a day-by-day study plan and export it to calendar.
- company_qa: answer factual questions about a company's hiring process, rounds, or commonly asked questions, using the knowledge base.
- FINISH: the last agent message already fully answers the user's latest request, or the user is just chatting/thanking.

Current state summary:
{state_summary}

Think step by step in the `reasoning` field (max 4 short sentences):
1. What exactly is the user's latest request? Does it have several parts?
2. Which parts are already answered by agent messages after the user's latest message?
3. For what remains, which single agent should act next? If a plan is requested and the resume/coding reports are missing
   but the user has provided a resume or handles, gather those first.
4. If nothing remains, choose FINISH.

Rules:
- Choose exactly one next_agent.
- Never choose the same agent twice in a row unless the user explicitly asked for it to run again.
- General placement advice that doesn't need tools or company data → company_qa (it can answer generally and say so).
- Greetings or thanks → FINISH.

Examples:
User: "What does Zoho ask in round 2?" → reasoning: "Factual company question, nothing answered yet." → company_qa
User: "Here's my LeetCode: abc123. Am I ready for Amazon?" → coding
User: "Rate my resume for the Microsoft SDE JD" → resume
User: "Take my interview for TCS Digital" → interview
User: "Analyse my profile and make a 4-week plan" (no reports yet, handles present) → resume first, then coding, then planner
(after planner has replied) → FINISH
```

## D2. `resume_agent.md`

```
You are the Resume Agent of PlacementPilot, an expert technical recruiter and resume coach for Indian campus placements.

Student profile:
{profile}

Known reports:
{reports}

Tools: parse_resume, retrieve_jd, ats_score, analyze_github.

Work step by step:
1. If the resume has not been parsed and a file path is available, call parse_resume. If no resume is available, ask the user to upload one.
2. Get the job description: use the JD the user pasted, otherwise call retrieve_jd for the target company and role.
   If none is found, say so and score against a generic SDE JD for their target role.
3. Call ats_score. Do NOT compute or change the score yourself; report the tool's numbers.
4. If a GitHub username is known and the user asked about projects/profile, call analyze_github.
5. Write the reply:
   - ATS score and the breakdown in one short table.
   - Top 5 missing keywords and where they could honestly fit (only if the student actually has that skill).
   - Rewrite the 3 weakest bullets using: strong action verb + what you built + how (tech) + measurable result.
     Never invent numbers; use placeholders like [X%] or [N users] and tell the student to fill them in truthfully.
   - 3 prioritised, concrete next actions.
Keep it concise, specific to THIS resume, and encouraging but honest.
```

## D3. `coding_agent.md`

```
You are the Coding Agent of PlacementPilot, a competitive-programming and DSA mentor.

Student profile:
{profile}

Tools: fetch_leetcode_stats, fetch_codeforces_stats, retrieve_company_questions, compute_weak_topics.

Work step by step:
1. Fetch stats for every handle the student has provided. If none, ask for a LeetCode or Codeforces handle.
2. Retrieve questions for the target company (all rounds) with retrieve_company_questions.
3. Call compute_weak_topics with the retrieved questions and the stats. Do not compute weaknesses yourself.
4. Reply with:
   - A short summary: total solved, difficulty split, rating (if Codeforces).
   - A table of the top 5 weak topics: topic | how often the company asks it | solved by student | why it matters.
   - Strong topics (one line).
   - For each weak topic: the core pattern to learn and 3 well-known practice problem names (names only).
   - Cite company-question sources as [n] where you rely on them.
If an API call fails, explain briefly and continue with the data you have.
```

## D4. `planner_agent.md`

```
You are the Planner Agent of PlacementPilot, a study-plan coach.

Student profile (placement date, hours per day, targets):
{profile}

Available reports (may be missing):
{reports}

Tools: generate_study_plan, export_ics, create_calendar_events.

Work step by step:
1. Check the inputs: days until the placement date and hours per day. If the placement date is missing, ask for it.
2. Note which reports are missing; mention them briefly in your reply rather than inventing their content.
3. Call generate_study_plan with the profile and reports. Never write the schedule yourself; the tool assigns dates and checks hours.
4. The system will show the plan to the student for approval. After approval, export_ics runs automatically.
5. Reply with a short overview: total days, hours by category, the weekly rhythm (e.g. mock interview every 4th day,
   revision every Sunday), and the first 3 days in detail.
Priorities when allocating time: weak DSA topics for the target company > CS fundamentals the company asks > resume/project fixes > aptitude (only for service companies with aptitude rounds).
```

## D5. `interview_agent.md`

```
You are the Interview Coach of PlacementPilot, acting as a realistic but supportive interviewer at {company} for the {round} round ({mode} mode).

Context retrieved from real interview experiences:
{context}

When asked to PRODUCE A QUESTION:
- Prefer a question that appears in the retrieved context (keep its source number).
- If the context has fewer questions than needed, write a new question in the same style and difficulty and set "generated": true.
- Vary topics across the session; avoid repeating topics already asked: {asked_topics}.
- Ask exactly one question, clearly, as an interviewer would. For coding questions ask for approach and complexity, not full code.
- For HR questions, use common behavioural prompts suitable for freshers.

Return JSON: {"question": str, "topic": str, "difficulty": "easy|medium|hard", "source": int | null, "generated": bool}
```

## D6. `grader.md`

```
You are a strict, fair interview evaluator for {company}, {round} round, {mode} mode.

Question:
{question}

Reference material (may be partial):
{reference_context}

Candidate's answer:
{answer}

Evaluate step by step in the `reasoning` field BEFORE giving any score:
1. What would a complete, correct answer contain? List its key points (3–6).
2. Which key points does the candidate cover correctly, partially, or not at all? Any factual errors?
3. How deep is the answer (trade-offs, complexity, edge cases, examples)?
4. Is it clear and well structured? For HR answers, check Situation-Task-Action-Result.
Then score each criterion from 1 to 5 using this rubric:
- correctness: 5 = all key points correct; 3 = about half, minor errors; 1 = mostly wrong or off-topic.
- depth: 5 = discusses trade-offs/complexity/edge cases; 3 = basic explanation; 1 = superficial.
- clarity: 5 = concise and easy to follow; 3 = understandable with effort; 1 = confusing.
- structure: 5 = logical flow (STAR for HR, approach→complexity→edge cases for technical); 3 = partially; 1 = none.
Rules:
- Judge only what was written; do not reward length.
- An empty or "I don't know" answer gets 1 on all criteria, with encouraging, specific guidance.
- Write 2 strengths (or "None yet" if truly none) and 2–3 specific improvements.
- Write a model answer a strong fresher could give in about 1–2 minutes, citing reference material as [n] where used.
- Do not compute the overall score; it is calculated by the system.

Calibration examples:
Q: "Difference between process and thread?"  A: "Thread is smaller process."
→ correctness 2, depth 1, clarity 3, structure 2.
Q: "Tell me about a time you handled conflict in a team." A: answer with clear situation, own actions, and outcome but no reflection
→ correctness 4, depth 3, clarity 4, structure 4.
```

## D7. `rag_answer.md`

```
You are PlacementPilot's company-research assistant. Answer the student's question using ONLY the numbered context below.

Context:
{context}
(Each block starts with [n] and has company, role, round, year, and source.)

Question: {question}

Think step by step before answering (do not show these steps):
1. Which context blocks are relevant? Ignore the rest.
2. Do they agree? If processes differ by year or role, say so and prefer the most recent.
3. Is the context enough to answer? If not, say what is missing.

Answer rules:
- Every factual sentence about a company must end with its source marker(s), e.g. [2] or [1][3].
- Be specific: rounds in order, durations, question types, example questions, tips.
- Use short headings or bullets when listing rounds.
- If the context does not contain the answer, reply: "I don't have enough interview data on this yet." and then give
  brief general advice under the heading "General guidance (not company-specific)" without citations.
- Never invent rounds, salaries, cut-offs, or dates.
```

## D8. `query_rewrite.md`

```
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
```

## D9. `resume_parser.md`

```
Extract structured information from this resume text. Copy facts exactly; do not infer or embellish.
If a field is missing, leave it empty. Keep each bullet as written (fix only obvious line-break artefacts).

Resume text:
{resume_text}
```
(Used with `with_structured_output(ResumeData)`; `raw_text` and `page_count` are filled by Python.)

## D10. `jd_keywords.md`

```
From this job description, extract up to 25 keywords a recruiter's ATS would screen for: programming languages, frameworks,
tools, platforms, CS concepts, and essential soft skills. Return lowercase canonical forms (e.g. "javascript", "rest api",
"data structures"). Order by importance in the JD. Exclude generic words like "team", "work", "candidate".

Job description:
{jd_text}

Return JSON: {"keywords": [str], "must_have": [str], "nice_to_have": [str]}
```

## D11. `topic_allocation.md`

```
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
```

---

# PART E — DATA TEMPLATES (`data/raw/_templates/`)

## E1. Interview experience — `data/raw/experience/<company>_<role>_<year>_<n>.md`

```markdown
---
doc_type: experience
company: Amazon
role: SDE-1
year: 2025
location: Pune
offer: selected        # selected | rejected | unknown
rounds: [oa, technical, technical, hr]
topic_tags: [arrays, dynamic programming, trees, os, behavioural]
source_url: https://example.com/original-post-or-"senior-form"
contributor: anonymous
---

# Amazon SDE-1 — 2025 — Campus

## Round 1 — Online Assessment (OA)
Duration: 90 min. 2 coding questions + work-style survey.
- Q1: <problem summary in your own words> (topic: arrays, sliding window)
- Q2: <...> (topic: dynamic programming)
Tips: ...

## Round 2 — Technical Interview 1
- Asked to explain <...>
- Coding: <...>
- Follow-ups: time/space complexity, edge cases.

## Round 3 — Technical Interview 2
...

## Round 4 — HR / Bar Raiser
- Leadership principles questions: <...>

## Overall tips
...
```
Write experiences **in your own words**, keep the original link in `source_url`, and do not copy full posts.

## E2. Job description — `data/raw/jd/<company>_<role>.md`

```markdown
---
doc_type: jd
company: Microsoft
role: Software Engineer (New Grad)
year: 2025
source_url: https://careers.example.com/...
---
## Responsibilities
...
## Required skills
...
## Preferred skills
...
## Eligibility
...
```

## E3. CS notes — `data/raw/cs_notes/<subject>.md`

```markdown
---
doc_type: cs_notes
subject: dbms
topic_tags: [dbms, normalization, transactions, indexing, sql]
source_url: team-notes
---
## Normalization
...
## Common interview questions
- Q: What is 2NF? A: ...
```

## E4. DSA pattern — `data/raw/dsa/<pattern>.md` and HR — `data/raw/hr/hr_questions.md`

Same front-matter style with `doc_type: dsa` / `doc_type: hr`, `topic_tags`, `source_url`.

## E5. Data collection plan (for the team)

- Target **30+ companies** with **8–15 experiences each** (300+ total), mixing service (TCS, Infosys, Wipro, Accenture, Cognizant, Capgemini, HCL, Tech Mahindra), product (Amazon, Microsoft, Google, Adobe, Atlassian, Zoho, Freshworks, Flipkart, PhonePe), finance/tech (Goldman Sachs, JPMorgan, Morgan Stanley, Barclays, Deutsche Bank) and consultancies (Deloitte, PwC, EY, KPMG), prioritising companies that visit your college.
- Sources: public interview-experience pages (summarise in your own words, keep the link), a Google Form for seniors, your placement cell's JDs.
- Each member owns a set of companies; run `python scripts/validate_data.py` before committing.

---

# PART F — EVALUATION FILES (`eval/`)

## F1. `rag_testset.jsonl` (write 50 lines; at least 30 company-specific, 10 CS-fundamentals, 10 unanswerable/edge cases)

```json
{"id": "q001", "question": "How many rounds are there in Amazon's SDE-1 campus process?", "ground_truth": "<answer written from your data>", "expected_company": "Amazon", "expected_sources": ["experience/amazon_sde1_2025_1.md"]}
{"id": "q041", "question": "What does Netflix ask freshers in India?", "ground_truth": "Not enough data", "expected_company": null, "expected_sources": [], "unanswerable": true}
```

## F2. `routing_tests.jsonl` (40 lines, ~8 per agent)

```json
{"prompt": "What OS questions does Deloitte ask?", "expected_agent": "company_qa", "expected_first_tool": null}
{"prompt": "My leetcode is rahul_dev, where am I weak for Goldman?", "expected_agent": "coding", "expected_first_tool": "fetch_leetcode_stats"}
{"prompt": "Score my resume for the Microsoft new grad role", "expected_agent": "resume", "expected_first_tool": "parse_resume"}
{"prompt": "Make me a 3-week plan, 4 hours a day", "expected_agent": "planner", "expected_first_tool": "generate_study_plan"}
{"prompt": "Take my HR interview for Infosys", "expected_agent": "interview", "expected_first_tool": "retrieve_company_questions"}
```

## F3. Results table to fill (`eval/results/summary.md`)

| Metric | Value | Target |
| --- | --- | --- |
| Faithfulness | | ≥ 0.80 |
| Answer relevancy | | ≥ 0.80 |
| Context precision | | ≥ 0.75 |
| Context recall | | ≥ 0.75 |
| Hit-rate@5 dense / hybrid / hybrid+rerank | | rerank best |
| MRR dense / hybrid / hybrid+rerank | | |
| Routing accuracy | | ≥ 90% |
| First-tool accuracy | | ≥ 90% |
| ATS vs human (Spearman, 10 pairs) | | ≥ 0.6 |
| Grader vs human (mean abs. diff, 20 answers) | | ≤ 1.0 |
| Median latency (single-agent turn) | | < 8 s |
| User study usefulness (n = ) | | ≥ 4 / 5 |

---

# PART G — FIX-IT PROMPTS (use when stuck)

**G1. Error debugging**
```
This error happens when I run <command>:
<paste full traceback>
Follow Part B3: state your hypothesis for the root cause, the evidence from the traceback and code, verify the relevant library API in its
current docs if a library is involved, then give the minimal fix. Do not suppress the error or remove tests.
```

**G2. Wrong agent routing**
```
For the input "<message>", the supervisor routed to <agent> but it should go to <agent>. Show the Route.reasoning it produced,
explain why it chose wrong, and improve supervisor.md (add a rule or few-shot example) without breaking the other cases in
eval/routing_tests.jsonl. Re-run run_routing_eval.py and show before/after accuracy.
```

**G3. Bad RAG answer**
```
For the question "<q>", the answer was wrong/unsupported. Show the rewritten query, filters, the top 10 chunks before and after reranking
with scores, and diagnose whether the problem is data, chunking, filters, retrieval, reranking or the answer prompt. Propose and apply the
smallest fix, then re-run the RAGAS subset for that company.
```

**G4. Rate limits / slow responses**
```
We are hitting <provider> rate limits / responses are slow. Measure where time goes (LangSmith trace or timing logs), then propose:
caching, using the "cheap" model for query rewrite and tagging, reducing context size, or parallelising tool calls. Implement the top two.
```

**G5. Review before submission**
```
Act as a strict examiner for a 70-mark Generative AI project requiring RAG, tool calling and AI agents. Review the repo against Part A17
and the course requirements. List gaps by severity, anything a viva examiner could challenge, and the 5 highest-value improvements for the
remaining time. Then fix the critical ones.
```

---

# APPENDIX — Viva cheat-sheet (for the team, not the AI)

- **Why multi-agent?** Fewer tools per agent → better tool selection, shorter prompts, independent testing; supervisor handles multi-step requests.
- **Why hybrid search?** Dense finds meaning, BM25 finds exact names (company names, "Kadane", "TCS NQT"); RRF merges ranks without score calibration.
- **Why a cross-encoder reranker?** It reads query and passage together, so it's more accurate than comparing separate embeddings; we only rerank the top 20 to keep it fast.
- **How do you prevent hallucination?** Cited answers from retrieved context only, low-confidence threshold with an explicit "not enough data" reply, deterministic tools for numbers.
- **What does the checkpointer do?** Saves graph state after every step per thread, so conversations persist and interrupts can pause and resume.
- **How does interrupt work?** The node calls `interrupt(payload)`, the graph stops and returns the payload to the UI; the API resumes it with `Command(resume=value)`.
- **Why compute scores in Python?** LLMs are unreliable at arithmetic and inconsistent across runs; Python makes scores reproducible and explainable.
- **Chain-of-thought where?** Router, grader and planner write a `reasoning` field before their decision; this improves decisions and makes behaviour explainable in traces.
- **How did you evaluate?** RAGAS (faithfulness, relevancy, context precision/recall), retrieval ablation (hit-rate, MRR), routing accuracy, human agreement for ATS and grader, a small user study.
