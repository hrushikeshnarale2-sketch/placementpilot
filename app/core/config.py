"""Application settings loaded from environment variables / `.env`.

All secrets and model names live here so nothing is hard-coded elsewhere.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed view of the `.env` file. Field names map to upper-case env vars."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # LLM
    llm_provider: Literal["groq", "gemini", "ollama"] = "groq"
    llm_model: str = "openai/gpt-oss-120b"
    llm_model_router: str = "openai/gpt-oss-20b"
    llm_model_judge: str = "openai/gpt-oss-120b"
    llm_model_cheap: str = "openai/gpt-oss-20b"
    groq_api_key: str | None = None
    google_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"

    # External APIs
    github_token: str | None = None
    adzuna_app_id: str | None = None  # free keys from developer.adzuna.com; live job postings
    adzuna_app_key: str | None = None
    adzuna_country: str = "in"  # Adzuna market: in = India
    calendarific_api_key: str | None = None  # free key from calendarific.com; holidays in study plans
    calendarific_country: str = "IN"
    code_runner_enabled: bool = True  # "Run Code" in coding interviews, via the public wandbox.org (no key)
    wandbox_url: str = "https://wandbox.org"

    # Tracing
    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "placementpilot"

    # Storage
    database_url: str = "sqlite:///data/placementpilot.db"
    chroma_dir: str = "data/chroma"
    cache_dir: str = "data/.cache"
    checkpoint_db: str = "data/checkpoints.sqlite"  # LangGraph conversation memory

    # RAG
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"
    rerank_top_n: int = 20  # fused candidates scored by the cross-encoder; lower (e.g. 10) is faster on CPU
    rag_min_score: float = 0.3  # reranker scores are 0..1 (sigmoid); tune on eval/rag_testset.jsonl
    warmup_models: bool = True  # load embedder + reranker in the background at startup (first answer is fast)

    # Accounts
    auth_required: bool = True  # False = no login, anyone picks a user id (handy for local experiments)
    teacher_code: str | None = None  # teachers must enter this to sign up; unset = no teacher sign-ups
    cookie_secure: bool = False  # set True once the site is served over HTTPS
    docs_enabled: bool = True  # False on the public site: hides /docs, /redoc and /openapi.json
    session_days: int = 14
    # Real visitor address behind proxies (see app/api/client.py). 0 = no proxy: use the connection's address.
    trusted_proxy_hops: int = 0
    proxy_secret: str | None = None  # shared with the Cloudflare Worker, which sends it in X-PP-Proxy
    # Header a proxy sets to the visitor's address, e.g. cf-connecting-ip behind a Cloudflare Tunnel.
    # Only safe when the app cannot be reached except through that proxy (see app/api/client.py).
    client_ip_header: str = ""

    # Email checks at sign-up (see app/api/email_check.py and app/api/mailer.py)
    email_check_domain: bool = True  # refuse domains that cannot receive mail (DNS MX lookup)
    email_verification: bool = True  # send a 6-digit code; only takes effect once SMTP_HOST is set
    smtp_host: str | None = None  # smtp.gmail.com (Gmail app password) or smtp-relay.brevo.com
    smtp_port: int = 587  # 587 = STARTTLS, 465 = TLS from the start
    smtp_user: str | None = None
    smtp_password: str | None = None
    mail_from: str | None = None  # e.g. "PlacementPilot <you@gmail.com>"; defaults to SMTP_USER
    brevo_api_key: str | None = None  # Brevo's HTTPS API instead of SMTP, for hosts that block mail ports

    # Calendar
    enable_google_calendar: bool = False
    google_client_secrets_file: str = "credentials.json"
    timezone: str = "Asia/Kolkata"

    def path(self, relative: str) -> Path:
        """Resolve a project-relative path (e.g. `chroma_dir`) to an absolute one."""
        p = Path(relative)
        return p if p.is_absolute() else PROJECT_ROOT / p


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read `.env` once per process)."""
    return Settings()
