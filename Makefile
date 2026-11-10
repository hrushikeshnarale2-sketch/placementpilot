# PlacementPilot — common commands. On Windows, run these from Git Bash or WSL,
# or copy the command after each target.
PY ?= python

.PHONY: setup ingest ingest-samples ask api ui test eval lint docker smoke validate chat graph

setup:
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt
	@test -f .env || cp .env.example .env
	@echo "Setup done. Fill in .env, then run: make smoke"

smoke:
	$(PY) scripts/smoke_test.py

validate:
	$(PY) scripts/validate_data.py

ingest:
	$(PY) -m app.rag.ingest --rebuild --exclude-samples

ingest-samples:
	$(PY) -m app.rag.ingest --rebuild

ask:
	$(PY) scripts/ask.py "$(Q)"

api:
	$(PY) -m uvicorn app.api.main:app --reload --port 8000

ui:  ## the pages are served by the API itself; this just reminds you where
	@echo "Run 'make api', then open http://localhost:8000"

test:
	$(PY) -m pytest -q

eval:
	$(PY) -m pip install -r requirements-eval.txt
	$(PY) eval/run_routing_eval.py
	$(PY) eval/run_ragas.py

lint:
	$(PY) -m ruff check app tests scripts

docker:
	docker build -t placementpilot .

chat:  ## terminal chat with the full agent graph
	$(PY) scripts/chat_cli.py --user demo

graph:  ## export the LangGraph diagram to docs/graph.mmd
	$(PY) scripts/draw_graph.py
