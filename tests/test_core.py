"""Tests for app.core: config, LLM factory selection, and cache decorator."""

import pytest

from app.core import cache as cache_mod
from app.core import config as config_mod
from app.core.llm import get_llm


@pytest.fixture(autouse=True)
def _fresh_settings(monkeypatch, tmp_path):
    """Isolate each test from the developer's real .env and cache."""
    monkeypatch.setitem(config_mod.Settings.model_config, "env_file", None)
    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    config_mod.get_settings.cache_clear()
    cache_mod._cache = None
    yield
    config_mod.get_settings.cache_clear()
    cache_mod._cache = None


def test_settings_defaults():
    s = config_mod.get_settings()
    assert s.llm_provider == "groq"
    assert s.timezone == "Asia/Kolkata"


def test_groq_requires_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        get_llm("cheap")


def test_groq_model_per_purpose(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL_ROUTER", "router-model")
    llm = get_llm("router")
    assert llm.model_name == "router-model"
    assert llm.temperature < 1e-6  # ChatGroq stores 0 as 1e-8


def test_ollama_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "llama3.1")
    llm = get_llm("agent")
    assert llm.model == "llama3.1"


def test_cached_skips_errors():
    calls = {"n": 0}

    @cache_mod.cached(ttl=60)
    def flaky(x: int) -> dict:
        calls["n"] += 1
        return {"error": "down"} if x < 0 else {"value": x}

    assert flaky(2) == {"value": 2}
    assert flaky(2) == {"value": 2}
    assert calls["n"] == 1  # second call served from cache
    flaky(-1)
    flaky(-1)
    assert calls["n"] == 3  # errors are not cached
