"""Shared helpers for the evaluation scripts in eval/ (loading test sets, saving results)."""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # lets `python eval/run_x.py` import the app package
    sys.path.insert(0, str(ROOT))

EVAL_DIR = ROOT / "eval"
RESULTS_DIR = EVAL_DIR / "results"


def load_jsonl(name: str) -> list[dict]:
    """Read eval/<name> (one JSON object per line, blank lines skipped)."""
    with open(EVAL_DIR / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def save_result(name: str, data: dict) -> Path:
    """Write eval/results/<name>.json with a timestamp, and return its path."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"{name}.json"
    payload = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), **data}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


def source_hit(paths: list[str], expected: list[str]) -> list[bool]:
    """For each retrieved chunk path: does it come from one of the expected files (prefix match)?"""
    return [any(p.startswith(e) for e in expected) for p in paths]
