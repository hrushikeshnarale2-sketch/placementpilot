# PlacementPilot API

Start it with `python -m uvicorn app.api.main:app --reload --port 8000` (or `make api`).
Interactive docs: http://localhost:8000/docs. Pages in `frontend/` are served from the same address.
The browser helper `frontend/api.js` wraps every call below (`PP.chat`, `PP.saveProfile`, ...).

| Method | Path | Body / params | Returns |
| --- | --- | --- | --- |
| GET | `/health` | | `{"status": "ok"}` |
| POST | `/profile` | Profile JSON (`user_id, name, branch, grad_year, target_companies, target_roles, placement_date, hours_per_day`, optional handles) | saved profile |
| GET | `/profile/{user_id}` | | profile, or 404 |
| POST | `/upload/resume` | multipart: `user_id`, `file` (.pdf/.docx, ≤ 5 MB) | `{file_path, resume_id, bytes}` |
| POST | `/chat` | `{user_id, message, thread_id?}` | SSE stream (below) |
| POST | `/resume_graph` | `{user_id, value, thread_id?}`; plan: `{"action": "approve"}` / `{"action": "edit", "instructions": "..."}` / `{"action": "reject"}`; interview: answer text or `"stop"` | SSE stream |
| GET | `/progress/{user_id}` | | ATS history, weak topics, plan + completion, interview trend |
| GET | `/plan/{user_id}` | | latest approved plan, or 404 |
| PATCH | `/plan/{user_id}/tasks/{index}` | `{"done": true}` | `{index, done, completion}` |
| GET | `/plan/{user_id}.ics` | | calendar file download |

## Chat stream events

Each event is `event: <name>` followed by one `data: <json>` line.

| Event | Data | Show it as |
| --- | --- | --- |
| `agent` | `{agent, reason}` | an "agent badge" (resume, coding, planner, interview, company_qa) |
| `token` | `{text}` | append to the answer being typed (company Q&A answers) |
| `tool` | `{agent, tools}` | tool chips, e.g. `parse_resume`, `ats_score` |
| `message` | `{agent, content, citations?, ics_path?, interview_summary?}` | a finished chat bubble; citations as expandable sources |
| `interrupt` | `type: "plan_approval"` → `{plan, summary, missing_reports}`; `type: "interview_question"` → `{question, topic, index, total, intro, feedback}` | plan table with Approve / Edit / Reject, or a question card with an answer box; send the choice to `/resume_graph` |
| `error` | `{message}` | an error banner |
| `final` | `{thread_id, interrupted}` | stop the loading spinner |
