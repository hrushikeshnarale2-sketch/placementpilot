"""FastAPI app (Part A13). Run:  uvicorn app.api.main:app --reload   then open http://localhost:8000

API docs with a "try it" button: http://localhost:8000/docs
The static frontend in frontend/ is served at the site root, so pages and API share one origin.
"""

import os
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth, chat, code, forum, jobs, profile, progress, upload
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


def show_links(links: list[str]) -> None:
    """Print where to open the site (set by run.py): this laptop, and phones or laptops on the same Wi-Fi."""
    if not links:
        return
    labels = ["This laptop", "Same Wi-Fi "]
    lines = [f"  {labels[min(i, 1)]}: {url}" for i, url in enumerate(links)]
    if len(links) == 1:
        lines.append("  (No Wi-Fi address found, so only this laptop can open it.)")
    log.info("PlacementPilot is running. Open it at:\n%s", "\n".join(lines))


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start the warm-up in a background thread so the server accepts requests immediately."""
    show_links(os.environ.get("PP_LINKS", "").split())
    if get_settings().warmup_models:
        threading.Thread(target=warm_up_models, name="warmup", daemon=True).start()
    yield


_docs = get_settings().docs_enabled
app = FastAPI(title="PlacementPilot API", version="0.1.0", lifespan=lifespan,
              description="Multi-agent placement-prep assistant: chat, resume, plan, interview and progress.",
              docs_url="/docs" if _docs else None, redoc_url="/redoc" if _docs else None,
              openapi_url="/openapi.json" if _docs else None)

# Pages may only load scripts, styles, fonts and data from this site. Inline style attributes are
# allowed (the UI sets positions with them); inline scripts are not, which blunts injected HTML.
# huggingface.co may frame the app because the Space page shows it in an iframe.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
       "frame-ancestors 'self' https://huggingface.co")
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Add browser security headers to every response (the API docs page loads its own CDN assets)."""
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        response.headers.setdefault(key, value)
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers.setdefault("Content-Security-Policy", CSP)
    if get_settings().cookie_secure:  # only over HTTPS: tells browsers to never use plain HTTP for a year
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response
# Allows opening the HTML files from another local dev server (e.g. VS Code Live Server) during development.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5500", "http://127.0.0.1:5500"],
                   allow_methods=["*"], allow_headers=["*"])



class RejectAmbiguousLength:
    """Refuse requests that carry both Content-Length and Transfer-Encoding (HTTP request smuggling).

    A proxy and this server could disagree on where such a request ends, letting a second, hidden request
    ride inside the first. No honest client sends both, so the safe answer is 400.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            names = {name.lower() for name, _ in scope["headers"]}
            if b"content-length" in names and b"transfer-encoding" in names:
                await send({"type": "http.response.start", "status": 400,
                            "headers": [(b"content-type", b"text/plain"), (b"connection", b"close")]})
                await send({"type": "http.response.body", "body": b"Bad request"})
                return
        await self.app(scope, receive, send)


app.add_middleware(RejectAmbiguousLength)  # added last, so it runs first

for module in (auth, profile, upload, chat, progress, jobs, code, forum):
    app.include_router(module.router)


class FreshStaticFiles(StaticFiles):
    """Static files the browser must re-check on every load (a cheap 304 when unchanged).

    Without this, browsers reuse cached CSS/JS after an update, so a new HTML page can run with
    old scripts and look half-updated.
    """

    async def get_response(self, path: str, scope):  # type: ignore[override]
        """Clean addresses: /chat serves chat.html, and old /chat.html links redirect to /chat."""
        name = path.rsplit("/", 1)[-1]
        if name.endswith(".html") and (Path(self.directory) / path).is_file():
            clean = path[: -len(".html")]
            target = "/" if clean == "index" else "/" + clean
            query = scope.get("query_string", b"").decode("latin-1")
            return RedirectResponse(target + ("?" + query if query else ""), status_code=301)
        if name and "." not in name and (Path(self.directory) / f"{path}.html").is_file():
            path = f"{path}.html"
        return await super().get_response(path, scope)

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
