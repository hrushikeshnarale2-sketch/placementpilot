"""Single LLM factory so models can be swapped per purpose without touching callers.

Purposes:
- router: supervisor routing (fast, deterministic)
- agent:  sub-agents that call tools and write answers
- judge:  answer grading (deterministic)
- cheap:  small utility calls (keyword extraction, query rewrite, smoke test)
"""

from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.config import Settings, get_settings

Purpose = Literal["router", "agent", "judge", "cheap"]

# Deterministic purposes use temperature 0; generation-heavy ones get a little variety.
_TEMPERATURE: dict[str, float] = {"router": 0.0, "judge": 0.0, "cheap": 0.0, "agent": 0.3}


def _model_name(settings: Settings, purpose: Purpose) -> str:
    """Pick the configured model name for a purpose."""
    return {
        "router": settings.llm_model_router,
        "agent": settings.llm_model,
        "judge": settings.llm_model_judge,
        "cheap": settings.llm_model_cheap,
    }[purpose]


def _groq_class():
    """ChatGroq whose structured output uses Groq's JSON-schema mode by default.

    The default ("function_calling") forces a tool call, and gpt-oss models sometimes answer with
    plain JSON text instead, which Groq rejects with `tool_use_failed`. JSON-schema mode
    constrains the reply itself, so it works reliably on these models.
    """
    from langchain_groq import ChatGroq

    class StructuredChatGroq(ChatGroq):
        def with_structured_output(self, schema=None, *, method=None, **kwargs):
            if method:
                return super().with_structured_output(schema, method=method, **kwargs)
            # gpt-oss occasionally returns an empty or invalid reply in one mode but not another,
            # so try JSON-schema first, then a forced tool call, then plain JSON mode.
            first, *rest = (super(StructuredChatGroq, self).with_structured_output(schema, method=m, **kwargs)
                            for m in ("json_schema", "function_calling", "json_mode"))
            return first.with_fallbacks(rest)

    return StructuredChatGroq


def get_llm(purpose: Purpose = "agent", temperature: float | None = None) -> BaseChatModel:
    """Build a chat model for `purpose` using the provider set in `LLM_PROVIDER`.

    Imports are done lazily so a missing optional provider package only fails
    when that provider is actually selected.
    """
    settings = get_settings()
    model = _model_name(settings, purpose)
    temp = _TEMPERATURE[purpose] if temperature is None else temperature

    if settings.llm_provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY is not set. Add it to .env (free key: console.groq.com).")
        extra = {}
        if "gpt-oss" in model:
            # Low hidden reasoning keeps replies fast and avoids empty replies when reasoning uses up the
            # output budget; the judge gets a little more because grading needs careful comparison.
            extra["reasoning_effort"] = "medium" if purpose == "judge" else "low"
        return _groq_class()(model=model, temperature=temp, api_key=settings.groq_api_key,
                             timeout=30, max_retries=2, **extra)

    if settings.llm_provider == "gemini":
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY is not set. Add it to .env (free key: aistudio.google.com).")
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model, temperature=temp,
                                      google_api_key=settings.google_api_key, max_retries=2)

    if settings.llm_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(model=model, temperature=temp, base_url=settings.ollama_base_url)

    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
