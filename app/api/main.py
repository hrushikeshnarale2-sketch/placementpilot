"""FastAPI app (Part A13). Run:  uvicorn app.api.main:app --reload   then open http://localhost:8000

API docs with a "try it" button: http://localhost:8000/docs
The static frontend in frontend/ is served at the site root, so pages and API share one origin.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, chat, profile, progress, upload
from app.core.config import PROJECT_ROOT
from app.core.logging import setup_logging

FRONTEND_DIR = PROJECT_ROOT / "frontend"

setup_logging()
app = FastAPI(title="PlacementPilot API", version="0.1.0",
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
