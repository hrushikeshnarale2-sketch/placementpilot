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

## Project layout

See `CLAUDE.md` (sections A7 and A15) for the architecture and folder structure.
