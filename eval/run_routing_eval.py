"""Routing accuracy: does the supervisor send each message to the right agent?

Compares the LLM router (prompt D1, structured output) with the keyword fallback router on
eval/routing_tests.jsonl. Needs an LLM key in .env (the keyword baseline needs nothing).

    python eval/run_routing_eval.py      # writes eval/results/routing.json
"""

import time
from collections import Counter

from common import load_jsonl, save_result
from langchain_core.messages import AIMessage, HumanMessage

from app.core.schemas import Route
from app.graph.supervisor import keyword_route, route


def build_state(case: dict) -> dict:
    messages = [HumanMessage(case["message"])]
    for _role, name, content in case.get("history", []):
        messages.append(AIMessage(content=content, name=name))
    return {"messages": messages, "user_profile": {"name": "Eval Student", "target_companies": ["TCS"],
                                                   "target_roles": ["Software Engineer"]}}


def llm_router():
    from app.core.llm import get_llm

    return get_llm("router").with_structured_output(Route)


def main() -> None:
    cases = load_jsonl("routing_tests.jsonl")
    router = llm_router()
    rows, confusion = [], Counter()
    for case in cases:
        start = time.perf_counter()
        decision = route(build_state(case), router)  # falls back to keywords if the LLM call fails
        seconds = time.perf_counter() - start
        baseline = "FINISH" if case.get("history") else keyword_route(case["message"])
        rows.append({"message": case["message"], "expected": case["expected"], "llm": decision.next_agent,
                     "keyword": baseline, "reason": decision.reasoning, "seconds": round(seconds, 2)})
        confusion[(case["expected"], decision.next_agent)] += 1
        mark = "ok " if decision.next_agent == case["expected"] else "XX "
        print(f"{mark}{case['expected']:>10} <- {decision.next_agent:<10} {case['message'][:60]}")

    n = len(rows)
    llm_acc = sum(r["llm"] == r["expected"] for r in rows) / n
    kw_acc = sum(r["keyword"] == r["expected"] for r in rows) / n
    path = save_result("routing", {
        "cases": n, "llm_accuracy": round(llm_acc, 3), "keyword_accuracy": round(kw_acc, 3),
        "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 2),
        "confusion": [{"expected": e, "predicted": p, "count": c} for (e, p), c in sorted(confusion.items())],
        "errors": [r for r in rows if r["llm"] != r["expected"]], "rows": rows})
    print(f"\nLLM router accuracy {llm_acc:.0%}  |  keyword baseline {kw_acc:.0%}  ({n} cases)\nSaved {path}")


if __name__ == "__main__":
    main()
