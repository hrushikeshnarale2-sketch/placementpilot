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
    llm_model: str = "llama-3.3-70b-versatile"
    llm_model_router: str = "llama-3.1-8b-instant"
    llm_model_judge: str = "llama-3.3-70b-versatile"
    llm_model_cheap: str = "llama-3.1-8b-instant"
    groq_api_key: str | None = None
    google_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"

    # External APIs
    github_token: str | None = None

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
    rag_min_score: float = 0.3  # reranker scores are 0..1 (sigmoid); tune on eval/rag_testset.jsonl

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
