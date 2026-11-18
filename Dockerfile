# PlacementPilot API + web UI in one image.
#   Local:  make docker && docker run --env-file .env -p 8000:8000 placementpilot
#   Hosted: python scripts/deploy_space.py <user>/placementpilot   (see docs/DEPLOY.md)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.hf PORT=8000

# Hosts such as Hugging Face Spaces run the container as user 1000, so the app must not need root.
RUN useradd --create-home --uid 1000 pilot
WORKDIR /app

# CPU-only torch first: the default wheel bundles GPU libraries and makes the image several GB larger.
COPY requirements.txt .
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

COPY --chown=pilot . .
RUN mkdir -p data/uploads data/exports data/state .hf && chown -R pilot /app
USER pilot

# Build the knowledge base and download both models now, so a cold start takes seconds instead of
# minutes. Ingest needs no API key: every chunk that needs topic tags already carries them.
RUN python -m app.rag.ingest --rebuild --exclude-samples \
 && python -c "from app.core.config import get_settings; from app.rag.reranker import _load_model; _load_model(get_settings().reranker_model)"

EXPOSE 8000
# The visitor's real address is worked out in app/api/client.py, not by uvicorn: trusting every
# X-Forwarded-For entry (--forwarded-allow-ips='*') would let anyone fake an address to dodge rate limits.
# The host's proxy appends the address it saw, so the last entry is the one to believe.
ENV TRUSTED_PROXY_HOPS=1
CMD ["sh", "-c", "uvicorn app.api.main:app --host 0.0.0.0 --port ${PORT} --no-proxy-headers"]
