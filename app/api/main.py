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


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}


# Mounted last so API routes win; html=True serves index.html for "/".
if (FRONTEND_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
