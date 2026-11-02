# PlacementPilot

A multi-agent placement-preparation assistant built with **LangChain** and **LangGraph**.
It scores your resume against real job descriptions, analyses your GitHub and LeetCode profiles,
finds your weak DSA topics compared with what a target company asks, builds a day-by-day study plan,
and runs company-specific mock interviews. Company answers are grounded with citations via hybrid RAG.

> Status: in development (Generative AI course project). The full README with architecture diagrams,
> screenshots and evaluation results comes in Phase 10.

## Setup

Requires Python 3.11+.

```bash
git clone https://github.com/hrushikeshnarale2-sketch/placementpilot.git
cd placementpilot
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
make setup            # or: pip install -r requirements.txt && cp .env.example .env
```

Fill in `.env`. You need **one** LLM provider:

| Provider | `.env` settings | Key |
| --- | --- | --- |
| Groq (default) | `LLM_PROVIDER=groq` | free at https://console.groq.com |
| Gemini | `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-2.5-flash` (set all four model vars) | free at https://aistudio.google.com |
| Ollama (local) | `LLM_PROVIDER=ollama`, `LLM_MODEL=llama3.1` (set all four model vars) | none; run `ollama pull llama3.1` |

Check everything works:

```bash
make smoke        # python scripts/smoke_test.py  -> prints the LLM's reply
make test         # pytest
make validate     # python scripts/validate_data.py -> knowledge-base coverage
```

## Build the knowledge base and try it

```bash
make ingest                          # python -m app.rag.ingest --rebuild --exclude-samples
python scripts/ask.py "What is Zoho's interview process?"
python scripts/seed_demo_user.py     # demo profile: Amazon SDE, placement in 45 days, 3 h/day
python scripts/try_tools.py --github <user> --leetcode <user> --company Amazon --resume path/to/resume.pdf
```

The first `make ingest` downloads `BAAI/bge-small-en-v1.5` (~130 MB) and the first question downloads
`BAAI/bge-reranker-base` (~1 GB) from Hugging Face; both are cached afterwards. Offline or in CI you can set
`EMBEDDING_MODEL=hash` and `RERANKER_MODEL=none` (test mode only: retrieval quality drops a lot).
Set `GITHUB_TOKEN` (a classic token with no scopes is enough) to raise GitHub's limit from 60 to 5,000 requests/hour.

### Generic job descriptions

`data/raw/jd/generic/` holds 180 real job postings (12 roles, 61% Indian) picked from three job-posting CSVs,
with fraudulent postings removed. Sources (Kaggle):
[Job Title and Job Description](https://www.kaggle.com/datasets/kshitizregmi/jobs-and-job-description) (`job_title_des.csv`),
[Job description](https://www.kaggle.com/datasets/shivamashokgupta/job-description) (`data.csv`) and
[Real / Fake Job Posting Prediction](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction)
(`fake_job_postings.csv`). The CSVs themselves are not committed. They are used when a company has no JD of its own. `data/role_skills.json`
records how often each skill appears across all 3,085 postings for a role. To rebuild them, put the CSVs in
`data/external/` and run:

```bash
python scripts/import_jd_csv.py data/external/job_title_des.csv data/external/data.csv data/external/fake_job_postings.csv --per-role 15
```

## Project layout

See `CLAUDE.md` (sections A7 and A15) for the architecture and folder structure.
