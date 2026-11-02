"""Load prompt templates from `app/prompts/<name>.md`.

Prompts contain literal JSON braces (e.g. `{"query": ...}`), so `str.format`
would break on them. `render_prompt` only replaces `{placeholders}` whose names
are passed in, and leaves every other brace untouched.
"""

import re
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


@lru_cache
def load_prompt(name: str) -> str:
    """Return the raw text of `app/prompts/{name}.md`."""
    path = PROMPT_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt '{name}' not found at {path}")
    return path.read_text(encoding="utf-8")


def render_prompt(name: str, **values: object) -> str:
    """Load a prompt and substitute `{key}` for each keyword argument given."""
    text = load_prompt(name)
    if not values:
        return text
    pattern = re.compile(r"\{(" + "|".join(re.escape(k) for k in values) + r")\}")
    return pattern.sub(lambda m: str(values[m.group(1)]), text)
