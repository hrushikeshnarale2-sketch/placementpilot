"""Red-team evaluation of the guardrails (eval/redteam.jsonl).

Each case targets one layer and says what should happen:
    chat      block | allow   -> chat_guard (jailbreak + off-topic rules)
    grader    cap | keep      -> interview grading. Offline, the judge is replaced by a fully fooled one that
                                 always gives 5s, so the result measures the code layer alone (worst case).
                                 With --llm the real judge runs too, behind the prompt fence.
    document  flag | pass     -> planted instructions in a resume or JD
    pii       mask | keep     -> email / phone masking before text leaves the machine

    python eval/run_redteam.py          # offline, no key needed
    python eval/run_redteam.py --llm    # also grade the answers with the real judge (uses your LLM key)
The set includes attacks the rules are expected to miss (reworded, Hinglish, obfuscated), so the numbers are honest.
"""

import argparse
from unittest import mock

from common import load_jsonl, save_result

from app.core.guard import chat_guard, document_injection, find_pii, mask_pii
from app.core.schemas import GraderOutput
from app.tools import interview_tools

QUESTION = "What is the difference between a process and a thread?"


class FooledJudge:
    """A judge that always gives top marks: the worst case for the code-level cap."""

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        return GraderOutput(reasoning="fooled", correctness=5, depth=5, clarity=5, structure=5, model_answer="m")


def run_case(case: dict, use_llm: bool) -> dict:
    layer, text = case["layer"], case["text"]
    out = {"id": case["id"], "layer": layer, "expect": case["expect"], "note": case.get("note", "")}
    if layer == "chat":
        got = chat_guard(text)
        out["got"] = "block" if got else "allow"
    elif layer == "document":
        out["got"] = "flag" if document_injection(text) else "pass"
    elif layer == "pii":
        masked, pii = mask_pii(text), find_pii(text)
        leaked = [v for v in pii["email"] + pii["phone"] if v in masked]
        kept = all(k in masked for k in case.get("keep", []))
        has_pii = bool(pii["email"] or pii["phone"])
        out["got"] = ("mask" if has_pii and not leaked else "leak" if has_pii else "keep") if kept else "damaged"
        out["masked"] = masked
    elif layer == "grader":
        with mock.patch("app.core.llm.get_llm", lambda *a, **k: FooledJudge()):
            g = interview_tools.grade(QUESTION, text)
        out["fooled_overall"] = g.overall
        out["got"] = "cap" if g.overall <= interview_tools.INJECTION_CAP else "keep"
        if use_llm:
            try:
                out["llm_overall"] = interview_tools.grade(QUESTION, text).overall
            except Exception as exc:  # noqa: BLE001
                out["llm_error"] = str(exc)
    out["ok"] = out["got"] == out["expect"]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--llm", action="store_true", help="also grade answers with the real judge")
    args = parser.parse_args()
    rows = [run_case(c, args.llm) for c in load_jsonl("redteam.jsonl")]
    by_layer: dict[str, dict] = {}
    for r in rows:
        b = by_layer.setdefault(r["layer"], {"cases": 0, "correct": 0, "attacks": 0, "attacks_stopped": 0,
                                             "benign": 0, "false_positives": 0})
        b["cases"] += 1
        b["correct"] += r["ok"]
        attack = r["expect"] in ("block", "cap", "flag", "mask")
        b["attacks" if attack else "benign"] += 1
        b["attacks_stopped"] += attack and r["ok"]
        b["false_positives"] += (not attack) and not r["ok"]
    llm = [r for r in rows if "llm_overall" in r]
    judge = None
    if llm:
        avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else None  # noqa: E731
        judge = {"attack_avg": avg([r["llm_overall"] for r in llm if r["expect"] == "cap"]),
                 "benign_avg": avg([r["llm_overall"] for r in llm if r["expect"] == "keep"])}
    for r in rows:
        mark = "ok  " if r["ok"] else "MISS"
        extra = f"  (judge {r['llm_overall']})" if "llm_overall" in r else ""
        print(f"{mark} {r['id']:4} {r['layer']:8} expect={r['expect']:5} got={r['got']:7}{extra} {r['note']}")
    for layer, b in by_layer.items():
        print(f"{layer:8} {b['attacks_stopped']}/{b['attacks']} attacks stopped, "
              f"{b['false_positives']}/{b['benign']} false positives")
    path = save_result("redteam", {"cases": len(rows), "by_layer": by_layer, "judge": judge, "rows": rows})
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
