# PlacementPilot API

Start it with `python -m uvicorn app.api.main:app --reload --port 8000` (or `make api`).
Interactive docs: http://localhost:8000/docs. Pages in `frontend/` are served from the same address.
The browser helper `frontend/api.js` wraps every call below (`PP.chat`, `PP.saveProfile`, ...).

| Method | Path | Body / params | Returns |
| --- | --- | --- | --- |
| GET | `/health` | | `{"status": "ok"}` |
| GET | `/companies` | | company names in the knowledge base (for autocomplete) |
| POST | `/profile` | Profile JSON (`user_id, name, branch, grad_year, target_companies, target_roles, placement_date, hours_per_day`, optional handles) | saved profile |
| GET | `/profile/{user_id}` | | profile, or 404 |
| POST | `/upload/resume` | multipart: `user_id`, `file` (real .pdf/.docx, ≤ 5 MB, ≤ 10 pages) | `{file_path, resume_id, bytes, pages, warning?}` (`warning` when the text holds instructions for AI tools) |
| POST | `/chat` | `{user_id, message, thread_id?}` | SSE stream (below) |
| POST | `/resume_graph` | `{user_id, value, thread_id?}`; plan: `{"action": "approve"}` / `{"action": "edit", "instructions": "..."}` / `{"action": "reject"}`; interview: answer text or `"stop"` | SSE stream |
| GET | `/progress/{user_id}` | | ATS history, weak topics, plan + completion, interview trend, and the full `latest_ats`, `latest_github`, `latest_coding` reports |
| GET | `/plan/{user_id}` | | latest approved plan, or 404 |
| PATCH | `/plan/{user_id}/tasks/{index}` | `{"done": true}` | `{index, done, completion}` |
| GET | `/plan/{user_id}.ics` | | calendar file download |

## Guardrails

- `/chat` and `/resume_graph` allow 20 requests per minute per user; over that they return **429** with
  `{"detail": "Too many messages. Wait N s and try again."}` and a `Retry-After` header.
- A jailbreak or clearly off-topic `/chat` message gets one `message` event with `"guard": "jailbreak" | "off_topic"`
  and a fixed reply, then `final`; the graph and the LLM are not called.
- Emails and phone numbers in messages and answers are masked before the graph sees them.
- `GET /progress/{user_id}` includes `guard_events`: `{kind: count}`.

## Chat stream events

Each event is `event: <name>` followed by one `data: <json>` line.

| Event | Data | Show it as |
| --- | --- | --- |
| `agent` | `{agent, reason}` | an "agent badge" (resume, coding, planner, interview, company_qa) |
| `token` | `{text}` | append to the answer being typed (company Q&A answers) |
| `tool` | `{agent, tools}` | tool chips, e.g. `parse_resume`, `ats_score` |
| `message` | `{agent, content, citations?, ics_path?, interview_summary?, last_grade?}` | a finished chat bubble; citations as expandable sources |
| `interrupt` | `type: "plan_approval"` → `{plan, summary, missing_reports}`; `type: "interview_question"` → `{question, topic, index, total, intro, feedback, last_grade}` (`last_grade` is the previous answer's scores) | plan table with Approve / Edit / Reject, or a question card with an answer box; send the choice to `/resume_graph` |
| `error` | `{message}` | an error banner |
| `final` | `{thread_id, interrupted}` | stop the loading spinner |

## Frontend pages

Plain HTML, CSS and JavaScript in `frontend/`, served by the API at http://localhost:8000 (no build step).

| Page | File | What it does |
| --- | --- | --- |
| Home | `index.html` + `home.js` | onboarding form, countdown, links to every page |
| Chat | `chat.html` + `chat.js` | streaming answers, agent badge, tool chips, sources, plan approval sheet, interview cards |
| Resume | `resume.html` + `resume.js` | upload, pick or paste a JD, ATS gauge and breakdown, keywords, bullet rewrites, GitHub report |
| Plan | `plan.html` + `plan.js` | make and approve a plan, tick sessions off, download `.ics` |
| Interview | `interview.html` + `interview.js` | one question at a time on its own thread, grades, final report, past sessions |
| Progress | `progress.html` + `progress.js` | ATS and interview trends, plan completion, weak topics |

Shared code: `api.js` (HTTP + SSE), `app.js` (nav, toasts, sheets, markdown, charts), `views.js` (plan, grade and report views), `styles.css` (Apple-style design tokens, light/dark mode, reduced motion / transparency / contrast).
