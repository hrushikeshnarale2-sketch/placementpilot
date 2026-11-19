"""Run a student's code during a coding mock interview, on the public Wandbox compiler service.

Wandbox (wandbox.org) compiles and runs code in a sandbox and needs no key. It is a free community
service with its own per-IP limits, so we cap code size, rate-limit our endpoint and never retry a
run (running code twice is not harmless the way re-reading a GitHub profile is). Compiler names
change as versions are added, so we look them up from /api/list.json (cached a day) instead of
hard-coding "gcc-13.2.0".
"""

from typing import Literal

from app.core.cache import cached
from app.core.config import get_settings
from app.core.logging import get_logger
from app.tools.common import HTTPError, request_json, tool_error
from app.tools.sql_runner import run_sql

log = get_logger(__name__)

Language = Literal["python", "cpp", "c", "java", "javascript", "sql"]
# Our language key -> the "language" label Wandbox gives its compilers.
WANDBOX_LANGUAGE = {"python": "Python", "cpp": "C++", "c": "C", "java": "Java", "javascript": "JavaScript"}
MAX_CODE = 20_000
MAX_STDIN = 5_000
MAX_OUTPUT = 4_000
DAY = 24 * 3600


@cached(ttl=DAY)
def compiler_list() -> dict:
    """{"compilers": [...]} from Wandbox (cached a day), or {"error": ...} (not cached)."""
    try:
        return {"compilers": request_json("GET", f"{get_settings().wandbox_url}/api/list.json")}
    except HTTPError as exc:
        return {"error": str(exc)}


def pick_compiler(compilers: list[dict], language: str) -> str | None:
    """The first stable compiler for a language (Wandbox lists newest first; "-head" builds are nightly)."""
    label = WANDBOX_LANGUAGE.get(language)
    matches = [c for c in compilers if c.get("language") == label and c.get("displayable", True)]
    stable = [c for c in matches if "head" not in c.get("name", "")]
    chosen = (stable or matches or [None])[0]
    return chosen["name"] if chosen else None


def _clip(text: str | None) -> str:
    text = text or ""
    return text if len(text) <= MAX_OUTPUT else text[:MAX_OUTPUT] + "\n… (output cut)"


def run_code(language: str, code: str, stdin: str = "") -> dict:
    """Compile and run `code`. Returns {ok, status, output, error, compiler} or the tool error shape."""
    settings = get_settings()
    if not settings.code_runner_enabled:
        return tool_error("Running code is switched off.", "Set CODE_RUNNER_ENABLED=true in .env.")
    if language not in WANDBOX_LANGUAGE and language != "sql":
        return tool_error(f"Unsupported language: {language}.", f"Use one of {', '.join(WANDBOX_LANGUAGE)} or sql.")
    if not code.strip():
        return tool_error("There is no code to run.", "Write your solution first.")
    if len(code) > MAX_CODE or len(stdin) > MAX_STDIN:
        return tool_error("The code or input is too long.", f"Keep code under {MAX_CODE} and input under {MAX_STDIN} characters.")
    if language == "sql":  # runs here in a throwaway SQLite database; stdin holds the setup statements
        result = run_sql(code, stdin)
        return {**result, "output": _clip(result["output"]), "error": _clip(result["error"])}
    listing = compiler_list()
    if "error" in listing:
        return tool_error(f"Could not reach Wandbox: {listing['error']}", "Try again in a minute.")
    compiler = pick_compiler(listing["compilers"], language)
    if not compiler:
        return tool_error(f"Wandbox has no {WANDBOX_LANGUAGE[language]} compiler right now.", "Pick another language.")
    try:
        data = request_json("POST", f"{settings.wandbox_url}/api/compile.json", retries=0, timeout=20.0,
                            json={"compiler": compiler, "code": code, "stdin": stdin})
    except Exception as exc:  # noqa: BLE001  (timeouts, 4xx/5xx, rate limit)
        log.warning("Wandbox run failed: %s", exc)
        return tool_error(f"The run failed: {exc}", "Wandbox may be busy; wait a little and run again.")
    status, signal = str(data.get("status", "")), data.get("signal") or ""
    return {"ok": status == "0" and not signal, "status": status, "signal": signal, "compiler": compiler,
            "output": _clip(data.get("program_output")),
            "error": _clip((data.get("compiler_error") or "") + (data.get("program_error") or ""))}
