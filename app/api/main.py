"""FastAPI app (Part A13). Run:  uvicorn app.api.main:app --reload   then open http://localhost:8000

API docs with a "try it" button: http://localhost:8000/docs
The static frontend in frontend/ is served at the site root, so pages and API share one origin.
"""

import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, chat, profile, progress, upload
from app.core.config import PROJECT_ROOT, get_settings
from app.core.logging import get_logger, setup_logging

FRONTEND_DIR = PROJECT_ROOT / "frontend"

setup_logging()
log = get_logger(__name__)


def warm_up_models() -> None:
    """Run one tiny search so the embedder, Chroma and the reranker are loaded before the first question.

    Loading the models takes 10-30 s on a laptop CPU; without this the first student to ask a
    question pays that cost. Failures are only logged: the app still works, just slower at first.
    """
    start = time.perf_counter()
    try:
        from app.rag.retriever import get_retriever

        get_retriever().search("placement interview preparation", k=1)
        log.info("Models warmed up in %.1fs.", time.perf_counter() - start)
    except Exception as exc:  # noqa: BLE001 - warm-up is best effort
        log.warning("Model warm-up skipped: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start the warm-up in a background thread so the server accepts requests immediately."""
    if get_settings().warmup_models:
        threading.Thread(target=warm_up_models, name="warmup", daemon=True).start()
    yield


app = FastAPI(title="PlacementPilot API", version="0.1.0", lifespan=lifespan,
              description="Multi-agent placement-prep assistant: chat, resume, plan, interview and progress.")
# Allows opening the HTML files from another local dev server (e.g. VS Code Live Server) during development.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5500", "http://127.0.0.1:5500"],
                   allow_methods=["*"], allow_headers=["*"])

for module in (auth, profile, upload, chat, progress):
    app.include_router(module.router)


class FreshStaticFiles(StaticFiles):
    """Static files the browser must re-check on every load (a cheap 304 when unchanged).

    Without this, browsers reuse cached CSS/JS after an update, so a new HTML page can run with
    old scripts and look half-updated.
    """

    def file_response(self, *args, **kwargs):  # type: ignore[override]
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}


# Mounted last so API routes win; html=True serves index.html for "/".
if (FRONTEND_DIR / "index.html").exists():
    app.mount("/", FreshStaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
