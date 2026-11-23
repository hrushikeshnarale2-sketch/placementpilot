"""Turn a LangGraph run into Server-Sent Events for the browser.

Events (each is `event: <name>` + one JSON `data:` line):
    agent      {"agent": "planner"}                      the supervisor picked an agent
    token      {"text": "..."}                           a piece of the answer being written (RAG answers)
    message    {"agent", "content", "citations", ...}    a finished agent message
    tool       {"agent", "tools": [...]}                 tools the agent called
    interrupt  {...payload}                              the graph paused (plan approval / interview question)
    error      {"message": "..."}
    final      {"thread_id", "interrupted"}
"""

import json
import queue
import threading
from collections.abc import Iterator

from langchain_core.messages import AIMessage

from app.core.logging import get_logger

log = get_logger(__name__)
STREAM_TAG = "stream"


def sse(event: str, data: dict) -> str:
    """Format one SSE frame."""
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _message_event(m: AIMessage) -> list[str]:
    extra = {k: v for k, v in m.additional_kwargs.items() if k != "tools_called"}
    frames = [sse("message", {"agent": m.name or "assistant", "content": str(m.content), **extra})]
    if tools := m.additional_kwargs.get("tools_called"):
        frames.insert(0, sse("tool", {"agent": m.name, "tools": tools}))
    return frames


def _live_events(mode: str, data) -> Iterator[str]:
    """Events produced while the graph is still running."""
    if mode == "updates" and isinstance(data, dict):
        update = data.get("supervisor")
        if isinstance(update, dict) and update.get("next_agent") not in (None, "FINISH"):
            yield sse("agent", {"agent": update["next_agent"], "reason": update.get("route_reason", "")})
    elif mode == "messages":
        chunk, meta = data
        if STREAM_TAG in (meta.get("tags") or []) and getattr(chunk, "content", ""):
            yield sse("token", {"text": chunk.content})


def fixed_reply(thread_id: str, text: str, guard: str) -> Iterator[str]:
    """A reply decided by a guardrail, sent without running the graph (no LLM call)."""
    yield sse("message", {"agent": "assistant", "content": text, "guard": guard})
    yield sse("final", {"thread_id": thread_id, "interrupted": False})


KEEPALIVE_S = 15.0  # Cloudflare closes a response that sends nothing for 100 s, so a slow step needs pings


def _run_events(graph, graph_input, config: dict) -> Iterator[str]:
    try:
        for _ns, mode, data in graph.stream(graph_input, config, stream_mode=["updates", "messages"], subgraphs=True):
            yield from _live_events(mode, data)
    except Exception as exc:  # noqa: BLE001 - report to the browser instead of dropping the stream
        log.exception("Graph run failed")
        yield sse("error", {"message": str(exc)})


def with_keepalive(frames: Iterator[str], every_s: float = KEEPALIVE_S) -> Iterator[str]:
    """Pass frames through, adding an SSE comment (": ping") whenever none arrived for `every_s` seconds.

    The run happens in a worker thread so a long LLM call can't block the pings. Browsers ignore comments.
    """
    done = object()
    q: queue.Queue = queue.Queue()

    def pump() -> None:
        try:
            for frame in frames:
                q.put(frame)
        finally:
            q.put(done)

    threading.Thread(target=pump, daemon=True).start()
    while True:
        try:
            item = q.get(timeout=every_s)
        except queue.Empty:
            yield ": ping\n\n"
            continue
        if item is done:
            return
        yield item


def stream_run(graph, graph_input, config: dict) -> Iterator[str]:
    """Run the graph once (a new message or a resume) and yield SSE frames."""
    thread_id = config["configurable"]["thread_id"]
    seen = len(graph.get_state(config).values.get("messages", []))
    yield from with_keepalive(_run_events(graph, graph_input, config))
    state = graph.get_state(config)
    for m in state.values.get("messages", [])[seen:]:
        if not (isinstance(m, AIMessage) and m.content):
            continue
        if m.name == "interview" and "interview_summary" not in m.additional_kwargs:
            continue  # intro, questions and feedback were already sent inside each interrupt payload
        yield from _message_event(m)
    interrupts = [i.value for task in state.tasks for i in task.interrupts]
    for payload in interrupts:
        yield sse("interrupt", payload)
    yield sse("final", {"thread_id": thread_id, "interrupted": bool(interrupts)})
