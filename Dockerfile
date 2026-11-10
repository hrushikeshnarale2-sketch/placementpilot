# PlacementPilot API + web UI.  Build: make docker   Run: docker run --env-file .env -p 8000:8000 placementpilot
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Build the knowledge base at start-up if it is missing (needs the embedding model download the first time).
EXPOSE 8000
CMD ["sh", "-c", "test -f data/chunks.jsonl || python -m app.rag.ingest --rebuild --exclude-samples; uvicorn app.api.main:app --host 0.0.0.0 --port 8000"]
