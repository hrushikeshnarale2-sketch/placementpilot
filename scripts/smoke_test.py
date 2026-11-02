"""Smoke test: load config, ask the configured LLM to say OK, print the reply.

Run: python scripts/smoke_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # allow `python scripts/...`

from app.core.config import get_settings  # noqa: E402
from app.core.llm import get_llm  # noqa: E402
from app.core.logging import get_logger, setup_logging  # noqa: E402

logger = get_logger("smoke_test")


def main() -> int:
    """Return 0 if the LLM answered, 1 otherwise."""
    setup_logging()
    settings = get_settings()
    logger.info("Provider=%s cheap_model=%s", settings.llm_provider, settings.llm_model_cheap)
    try:
        reply = get_llm("cheap").invoke("Say OK").content
    except Exception as exc:  # smoke test should explain, not crash
        logger.error("LLM call failed: %s", exc)
        return 1
    print(f"LLM reply: {reply}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
