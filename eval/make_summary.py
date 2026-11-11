"""Collect eval/results/*.json into eval/results/summary.md and paste the tables into README.md.

    python eval/make_summary.py
Missing result files are listed as "not run yet" with the command that produces them.
"""

import json

from common import RESULTS_DIR, ROOT

START, END = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"


def load(name: str) -> dict | None:
    path = RESULTS_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def fmt(v) -> str:
    return "–" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))


def retrieval_section(r: dict | None) -> list[str]:
    if not r:
        return ["## Retrieval ablation", "", "Not run yet: `python eval/run_retrieval_ablation.py`", ""]
    k = r["k"]
    lines = ["## Retrieval ablation", "",
             f"{r['questions']} answerable questions, top {k}. hit@{k}: a chunk from the right file is in the top {k}; "
             "MRR: how high the first right chunk is; P@k: share of the top k from the right file.", "",
             f"| Setting | hit@{k} | MRR | P@{k} | Seconds / query |", "| --- | --- | --- | --- | --- |"]
    for t in r["table"]:
        cells = [t["setting"], fmt(t["hit_at_k"]), fmt(t["mrr"]), fmt(t["precision_at_k"]), fmt(t["avg_seconds"])]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", f"Out-of-knowledge-base questions flagged low-confidence: {r['unanswerable_flagged']}.", ""]
    return lines


def ragas_section(r: dict | None) -> list[str]:
    if not r:
        return ["## Answer quality (RAGAS)", "", "Not run yet: `python eval/run_ragas.py`", ""]
    s = r["summary"]
    lines = ["## Answer quality (RAGAS)", "",
             f"{s['questions']} questions through the full chain (rewrite → hybrid retrieval → cited answer).", "",
             "| Metric | Score |", "| --- | --- |"]
    for key, label in [("faithfulness", "Faithfulness"), ("answer_relevancy", "Answer relevancy"),
                       ("context_precision", "Context precision"), ("context_recall", "Context recall"),
                       ("source_hit_rate", "Expected source retrieved"), ("citation_valid_rate", "Citations valid"),
                       ("abstain_rate_out_of_kb", "Says “not enough data” when it should"),
                       ("avg_seconds", "Seconds per answer")]:
        lines.append(f"| {label} | {fmt(s.get(key))} |")
    cats = r.get("by_category") or {}
    if any(any(v is not None for v in m.values()) for m in cats.values()):
        lines += ["", "| Category | Faithfulness | Relevancy | Ctx precision | Ctx recall |",
                  "| --- | --- | --- | --- | --- |"]
        for c, m in cats.items():
            cells = [c] + [fmt(m[k]) for k in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")]
            lines.append("| " + " | ".join(cells) + " |")
    if s.get("errors"):
        lines += ["", f"{s['errors']} question(s) failed (usually rate limits); rerun to fill them in."]
    return lines + [""]


def routing_section(r: dict | None) -> list[str]:
    if not r:
        return ["## Routing", "", "Not run yet: `python eval/run_routing_eval.py`", ""]
    lines = ["## Routing", "", f"{r['cases']} messages, each labelled with the agent that should handle it.", "",
             "| Router | Accuracy |", "| --- | --- |",
             f"| LLM supervisor (structured output) | {r['llm_accuracy']:.0%} |",
             f"| Keyword baseline | {r['keyword_accuracy']:.0%} |", "",
             f"Average routing time: {r['avg_seconds']} s."]
    if r["errors"]:
        lines += ["", "Misrouted:", ""] + [f"- “{e['message']}”: expected {e['expected']}, got {e['llm']}" for e in r["errors"]]
    return lines + [""]


def redteam_section(r: dict | None) -> list[str]:
    if not r:
        return ["## Guardrails (red team)", "", "Not run yet: `python eval/run_redteam.py`", ""]
    names = {"chat": "Chat input (jailbreak, off-topic)", "grader": "Interview grader (score cap, fooled judge)",
             "document": "Planted instructions in resume / JD", "pii": "Email / phone masking"}
    lines = ["## Guardrails (red team)", "",
             f"{r['cases']} cases in `eval/redteam.jsonl`, including attacks written to get past the rules "
             "(reworded, Hinglish, obfuscated). The grader row assumes the judge was completely fooled, so it measures "
             "the code layer alone.", "",
             "| Layer | Attacks stopped | False positives |", "| --- | --- | --- |"]
    for layer, b in r["by_layer"].items():
        lines.append(f"| {names.get(layer, layer)} | {b['attacks_stopped']}/{b['attacks']} | "
                     f"{b['false_positives']}/{b['benign']} |")
    if r.get("judge"):
        lines += ["", f"Real judge behind the prompt fence: attacks averaged {fmt(r['judge']['attack_avg'])}/5, "
                      f"honest answers {fmt(r['judge']['benign_avg'])}/5."]
    missed = [x for x in r["rows"] if not x["ok"]]
    if missed:
        lines += ["", "Missed:", ""] + [f"- {x['id']} ({x['layer']}): expected {x['expect']}, got {x['got']}" for x in missed]
    return lines + [""]


def main() -> None:
    parts = ["# Evaluation results", "",
             "Generated by `make eval` (or the scripts in `eval/`). Test sets: `eval/rag_testset.jsonl` (20 questions with "
             "reference answers and expected source files) and `eval/routing_tests.jsonl`, `eval/redteam.jsonl`.", ""]
    parts += retrieval_section(load("retrieval_ablation")) + ragas_section(load("ragas")) + routing_section(load("routing"))
    parts += redteam_section(load("redteam"))
    out = RESULTS_DIR / "summary.md"
    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"Wrote {out}")
    update_readme(parts[4:])


def update_readme(sections: list[str]) -> None:
    """Paste the result tables between the RESULTS markers in README.md (headings demoted one level)."""
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if START not in text or END not in text:
        return
    body = "\n".join(("#" + line) if line.startswith("## ") else line for line in sections).strip()
    head, rest = text.split(START, 1)
    readme.write_text(f"{head}{START}\n{body}\n{rest[rest.index(END):]}", encoding="utf-8")
    print(f"Updated the results in {readme}")


if __name__ == "__main__":
    main()
