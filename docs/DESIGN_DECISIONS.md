# PlacementPilot: design decisions

Eight design questions about PlacementPilot, each answered the way you would in a viva:

- **Problem:** what the system has to do.
- **Why the obvious answer fails:** the constraints that rule out the simpler options.
- **What we chose:** the decision, and where it lives in the code.
- **Say it in one breath:** a short answer to give out loud.

Every claim points at a file you can open.

| # | Question | Short answer |
|---|---|---|
| 1 | How do you stop the bot making things up about companies? | RAG with numbered sources and `[n]` citations, and it abstains when the sources are weak |
| 2 | How do you find the right notes for exact names *and* vague questions? | Hybrid search: BM25 + vectors, fused by rank with RRF |
| 3 | How do you pick the best 5 notes and know when there is no answer? | A cross-encoder reranker on the top 20, with a confidence threshold |
| 4 | How does one chat box do five jobs? | A supervisor router and five specialist agents, with a hop limit |
| 5 | How are scores and dates trustworthy? | The LLM extracts, Python calculates |
| 6 | How does it wait for "Approve" or an interview answer? | LangGraph checkpoints with interrupt/resume |
| 7 | Why doesn't the screen look frozen while it thinks? | Server-sent events stream tokens, the active agent and tool status |
| 8 | How are logins kept safe? | scrypt hashing, an httpOnly session cookie, rate limits |

---

## 1. Answering company questions without making things up

**Problem.** A student asks "What does Zoho ask in round 2?". A plain LLM answers confidently from memory and invents rounds.

**Why the obvious answers fail.**
- *Paste all the notes into the prompt:* the knowledge base is far bigger than one model call can hold.
- *Let the model answer from memory:* the student can't check anything, and there is no link back to a source.
- *Always answer:* some companies have no notes at all, so a confident answer for them would be invented.
- *Fine-tune a model on the notes:* it goes stale whenever notes are added, still gives no citations, and costs GPU time.

**What we chose: retrieval-augmented generation (RAG).**
1. Search the notes for the few passages that match the question.
2. Number them `[1]..[k]` in the prompt.
3. Tell the model to answer *only* from those passages and to cite them as `[n]`. The UI turns each `[n]` into the source link.
4. If retrieval confidence is low, don't guess. For a named company the bot says there isn't enough data. For a general question ("how do I prepare for DSA?") it gives clearly labelled general guidance and points to PlacementPilot's own tools.

**Code:** `app/rag/chains.py` (`answer_with_citations`, `is_general_question`), `app/prompts/rag_answer.md`, `app/prompts/general_answer.md`.

**Say it in one breath:** *"The model never answers company questions from memory. We retrieve the relevant interview notes, number them, and the model must cite `[n]` for every claim. If nothing relevant is found, it says so instead of guessing."*

---

## 2. Finding the right notes when students phrase things two ways

**Problem.** Some questions use exact names ("TCS NQT coding section"). Others are vague ("how hard is their coding test?").

**Why the obvious answers fail.**
- *Vector (meaning) search only:* embeddings capture the gist, so "TCS NQT" and "Infosys InfyTQ" look almost the same. Rare names get blurred.
- *Keyword search only:* "how hard is their coding test" shares no words with "two medium problems in 90 minutes", so it misses.
- *Add the two scores together:* BM25 scores are unbounded (14.2, 9.8 …) while vector scores sit between 0 and 1. Keyword search would decide nearly everything.

**What we chose: hybrid search fused by rank (reciprocal rank fusion, RRF).**
- **BM25** keyword search catches exact rare words. A rare word like "NQT" counts for much more than "test".
- **Vector search** (bge-small embeddings in Chroma) catches paraphrases.
- **RRF** combines the two lists by *position*, not by score: `score(chunk) = Σ 1 / (60 + rank)`. A list that doesn't contain the chunk adds 0. Chunks that both searches agree on rise to the top. A chunk found by only one search still makes the list. The 60 flattens the curve so neither list overpowers the other.
- **Metadata filters** (company, round, doc type) run first, so both searches only look at the right company's notes.

Worked example (positions in keyword / vector lists):

| Chunk | Keyword | Vector | RRF total |
|---|---|---|---|
| A (1st, 10th) | 1/61 = 0.0164 | 1/70 = 0.0143 | 0.0307 |
| B (3rd, 3rd) | 1/63 = 0.0159 | 1/63 = 0.0159 | **0.0317** (wins) |
| C (1st, missing) | 1/61 = 0.0164 | 0 | 0.0164 |

**Code:** `app/rag/retriever.py` (`HybridRetriever.search`), `app/rag/rrf.py` (about 20 lines), `eval/run_retrieval_ablation.py` (compares BM25-only, vector-only and hybrid).

**Say it in one breath:** *"Keyword search catches exact names like NQT; vector search catches paraphrases. Their scores are on different scales, so we fuse by rank with RRF, scoring each chunk 1/(60 + rank) per list and adding them up, after filtering by company and round."*

---

## 3. Picking the best 5 out of 20, and knowing when there is no answer

**Problem.** After fusion there are about 20 decent candidates in loose order. The answer prompt only has room for about 5, and sometimes none of them are relevant.

**Why the obvious answers fail.**
- *Run a precise judge over the whole knowledge base:* too slow. A precise judge has to read the question and each passage together, once per passage.
- *Trust the first-stage order:* embeddings compare the question and the passage separately, so they miss subtle relevance.
- *Ask the LLM to grade its own answer afterwards:* that costs a second LLM call per question, and free APIs cap requests per day. Models also tend to rate their own answers too highly.

**What we chose: two-stage retrieval with a cross-encoder reranker and a threshold.**
- The **cross-encoder** (`BAAI/bge-reranker-base`, run locally) reads *question + passage together* for only the top 20 and gives each a relevance score from 0 to 1. We keep the best `k`.
- If the best score is below `RAG_MIN_SCORE` (0.3), the result is flagged `low_confidence`. The answer chain then says "not enough data" for a company question, or gives labelled general guidance for a general one.
- If the company filter returns nothing, we retry once with fewer filters and flag `fallback_used`.
- Cost: the reranker runs on the server's CPU and adds about 1–3 s. It needs **no extra LLM call**, which matters on free API quotas and free hosting.

**Code:** `app/rag/reranker.py`, `app/rag/retriever.py`, `rag_min_score` in `app/core/config.py`.

**Say it in one breath:** *"Cheap search narrows thousands of chunks to 20; a cross-encoder that reads the question and passage together picks the best 5. If even the best score is under a threshold, we abstain instead of answering from junk."*

---

## 4. One chat box that does five different jobs

**Problem.** The same box handles resume scoring, coding stats, study plans, mock interviews and company Q&A. Each job needs its own tools and instructions, about 12 tools in total.

**Why the obvious answers fail.**
- *One agent with every tool and one giant prompt:*
  - every message re-reads thousands of words of instructions and 12 tool descriptions, which is slow and burns free-tier tokens;
  - similar tools get mixed up, such as "find the Amazon JD" and "find Amazon questions";
  - rules for one job leak into another.
- *Route by keywords:* "I keep failing graph questions" has no "LeetCode" in it, and "Is my resume good enough for Zoho?" matches two jobs.
- *Pick one agent per message and stop:* "Make me a study plan" needs the coding report (weak topics) *first*, then the planner. A one-shot choice can't do two steps in order.
- *Let agents hand off freely:* a confused model can bounce between agents forever.

**What we chose: a supervisor (router) and five specialist agents.**
- **Specialists**, each with a short prompt and only its own tools:

  | Agent | Tools |
  |---|---|
  | Resume | parser, ATS score, JD search, GitHub |
  | Coding | LeetCode, Codeforces, company questions |
  | Planner | plan generator, ICS export |
  | Interview subgraph | question search, answer grader |
  | Company Q&A | RAG chain |

- **Supervisor:**
  - It is a small LLM call with **structured output**. It must return `{reasoning, next_agent}`, and `next_agent` can only be one of the five names or `FINISH`, so it can't invent an agent.
  - All agents share one model and one API key. An "agent" is just a different prompt and tool list. `get_llm(purpose)` only changes settings such as temperature.
- **The loop:** every agent returns control to the supervisor, which can send the work on. For "make me a plan" with no coding report yet, it routes **coding → planner**. If the student has no handles to analyse, the planner proceeds and says what is missing.
- **Guards enforced in code, not left to the model:**
  - at most **6 hops** per user turn;
  - the same agent can't run twice in a row (no ping-pong);
  - agents that fully answer a request (Q&A, interview, planner) finish without a second router call;
  - if the router LLM fails, a keyword router takes over.

**Code:** `app/graph/supervisor.py`, `app/graph/builder.py`, `app/graph/agents/`, `app/prompts/supervisor.md`, `MAX_HOPS` in `app/graph/state.py`.

**Say it in one breath:** *"A supervisor LLM with structured output picks which specialist acts next. Each specialist only sees its own few tools, so it stays focused. Control comes back to the supervisor so multi-step requests like 'plan' can go coding then planner, and a 6-hop limit stops loops."*

---

## 5. Scores and dates students can trust

**Problem.** An ATS score, a weak-topics list and a day-by-day calendar must be correct, repeatable and explainable.

**Why the obvious answers fail.**
- *Ask the LLM for a score:* the same resume can get 72 one time and 81 the next, with no breakdown.
- *Let the LLM write the dates:* it overbooks days and miscounts hours.
- *Pure rules with no model:* pulling skills out of free-text JDs and resumes is too fuzzy for regexes.

**What we chose: the LLM extracts, Python calculates.**
- The LLM returns **structured data** only: JD keywords, the parsed resume, topic-hour allocations.
- Python computes everything numeric:
  - **ATS score** = 0.40 keyword + 0.25 semantic + 0.15 sections + 0.10 impact + 0.10 format, and each part is shown in the UI.
  - **Weakness** = company frequency × (1 − min(solved / 30, 1)).
  - **Scheduler** assigns dates and times, inserts a mock every 4th day and a weekly revision, and never exceeds hours/day.
- Bullet rewrites never invent numbers. They use placeholders like `[X%]`.

**Code:** `app/tools/resume_tools.py`, `app/core/weakness.py`, `app/tools/planner_tools.py`.

**Say it in one breath:** *"The model is good at reading, bad at arithmetic. So it only extracts structured data, and plain Python computes the score, weak topics and calendar, which makes them repeatable and explainable."*

---

## 6. Stopping halfway for the student, then carrying on

**Problem.** Calendar export needs the student's **Approve**, and a mock interview must wait for each answer. That answer arrives minutes later, in a new HTTP request.

**Why the obvious answers fail.**
- *Keep the request open while waiting:* the request times out, and it ties up a worker.
- *Keep the paused run in memory:* it is lost on a server restart, and two students would clash over one global state.
- *Make the browser re-send everything:* this is fragile and lets the client tamper with the state.

**What we chose: checkpointed state with interrupt/resume (LangGraph).**
- At the pause, `interrupt(payload)` saves the whole run state to SQLite under the conversation's `thread_id`. The payload is a plan preview, or the next question.
- The browser shows Approve/Reject, or an answer box.
- `POST /resume_graph` calls `Command(resume=value)`, which continues from exactly that point.
- Each student has their own `thread_id`, and each interview session has a suffix on it.

**Code:** `app/graph/agents/interview_graph.py`, the planner agent, `/resume_graph` in `app/api/routes/chat.py`, the SqliteSaver checkpointer in `app/graph/builder.py`.

**Say it in one breath:** *"When we need the student, LangGraph interrupts and saves the whole run to a checkpoint keyed by their thread id. Their answer comes in a new request and resumes from that exact point, which survives restarts and keeps students separate."*

---

## 7. Showing life while a slow answer is being made

**Problem.** A turn can take several seconds over several agent hops. A blank screen feels broken.

**Why the obvious answers fail.**
- *One JSON reply at the end:* the student stares at nothing.
- *Polling every second:* wasteful and laggy.
- *WebSockets:* two-way and heavier than needed. The browser only listens during a turn.

**What we chose: server-sent events (SSE).** One long HTTP response pushes typed events:
- `agent`: which agent is working, shown as a badge;
- `tool`: tool name and status, shown as chips;
- `token`: words as they are written;
- `interrupt`: approval or question UI;
- `final`.

It is plain HTTP, so it passes through proxies and Cloudflare.

**Code:** `app/api/sse.py`, `app/api/routes/chat.py`, and the stream reader in `frontend/app.js`.

**Say it in one breath:** *"The chat endpoint streams server-sent events, so the student sees which agent and tool are working and the answer appears word by word, over plain HTTP with no polling."*

---

## 8. Knowing who is asking, safely

**Problem.** Students must only see their own data, and teachers see everyone's. Passwords must survive a database leak.

**Why the obvious answers fail.**
- *Store passwords, or fast hashes (MD5/SHA):* a leak is cracked in minutes with GPU guessing.
- *JWT in `localStorage`:* any injected script can read and steal it.
- *Unlimited login attempts:* passwords can simply be guessed.

**What we chose.**
- **scrypt** password hashing, which is salted and deliberately slow and memory-hard (Python standard library).
- **Server-side sessions:** a random token goes in an **httpOnly, SameSite=Lax** cookie (Secure when hosted). Only the token's hash is stored, so a leaked database doesn't leak live sessions.
- **Rate limits:** 8 login/signup attempts per minute per client, and 20 chat messages per minute.
- **Security headers:** CSP, nosniff, Referrer-Policy, and HSTS when hosted.

**Code:** `app/api/auth.py`, `app/api/routes/auth.py`, `app/api/ratelimit.py`, the security headers in `app/api/main.py`.

**Say it in one breath:** *"Passwords are scrypt-hashed with a salt. The login is a random token in an httpOnly cookie that scripts can't read, and we only store its hash. Logins are rate-limited."*

---

## Fixes made while working through these questions

- **General questions (1, 3):** questions that aren't about a specific company used to get a "not enough data" reply. They now get labelled general guidance that points to PlacementPilot's own features (`app/prompts/general_answer.md`).
- **Mock interview round mix-up (4, 6):** write-ups with a combined "Technical + HR" round were labelled technical, so HR questions leaked into technical sessions. Technical, coding, OA and aptitude sessions now drop behavioural questions. HR sessions pick them up from combined rounds (`is_hr_question`, `combined_hr_questions` in `app/graph/agents/interview_graph.py`).
