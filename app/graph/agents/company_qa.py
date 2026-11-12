"""Company Q&A node: rewrite -> hybrid retrieval -> cited answer (no tool loop needed)."""

from langchain_core.messages import AIMessage

from app.graph.context import last_human
from app.graph.state import PilotState
from app.rag.chains import answer_with_citations


def format_sources(citations: list[dict]) -> str:
    if not citations:
        return ""
    lines = [f"[{c['n']}] {c['title']} - {c['source_url']}" for c in citations]
    return "\n\nSources:\n" + "\n".join(lines)


def company_qa_node(state: PilotState) -> dict:
    messages = state.get("messages", [])
    idx, question = last_human(messages)
    history = messages[:idx] if idx > 0 else []
    targets = (state.get("user_profile") or {}).get("target_companies", [])
    result = answer_with_citations(question, history=history, target_companies=targets)
    # General questions are answered from PlacementPilot's own guidance, so no "not enough data" caption.
    low = result["low_confidence"] and not result.get("general")
    reply = AIMessage(content=result["answer"] + format_sources(result["citations"]), name="company_qa",
                      additional_kwargs={"citations": result["citations"], "low_confidence": low})
    return {"messages": [reply]}
