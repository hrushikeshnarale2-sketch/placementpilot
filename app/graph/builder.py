"""Assemble the main LangGraph (Part A7).

    START -> supervisor -> {resume, coding, interview, planner, company_qa} -> supervisor ... -> END
    planner -> planner_review (approval interrupt) -> planner (on edit) | supervisor

Conversation memory is a SQLite checkpointer keyed by `thread_id` (= user_id, plus a suffix for
separate chats), so a paused plan approval or interview survives an API restart.
"""

import sqlite3
import time
from functools import partial, wraps

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.agents.coding_agent import coding_node
from app.graph.agents.company_qa import company_qa_node
from app.graph.agents.interview_graph import build_interview_graph
from app.graph.agents.planner_agent import after_review, planner_node, planner_review_node
from app.graph.agents.resume_agent import resume_node
from app.graph.state import AGENTS, PilotState
from app.graph.supervisor import next_node, supervisor_node

log = get_logger(__name__)


def timed(name: str, fn):
    """Log how long a node takes, so slow steps (LLM, reranker) are easy to spot."""
    @wraps(fn)
    def wrapper(state):
        start = time.perf_counter()
        try:
            return fn(state)
        finally:
            log.info("node %s took %.1fs", name, time.perf_counter() - start)
    return wrapper


def default_checkpointer() -> SqliteSaver:
    """SqliteSaver on data/checkpoints.sqlite (check_same_thread=False: FastAPI uses a thread pool)."""
    path = get_settings().path(get_settings().checkpoint_db)
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


def build_graph(checkpointer=None, router=None, agent_model=None, grader=None, nodes: dict | None = None):
    """Compile the PlacementPilot graph.

    `router`, `agent_model`, `grader` and `nodes` (name -> replacement node function) let tests run the
    whole graph with fake models. Pass `checkpointer=False` to compile without memory (diagram export).
    """
    g = StateGraph(PilotState)
    impl = {
        "supervisor": partial(supervisor_node, router=router),
        "resume": partial(resume_node, model=agent_model),
        "coding": partial(coding_node, model=agent_model),
        "company_qa": company_qa_node,
        "planner": planner_node,
        "planner_review": planner_review_node,
        "interview": build_interview_graph(grader),
    }
    impl.update(nodes or {})
    for name, fn in impl.items():
        # The interview subgraph is a compiled graph, not a function; it is added as-is.
        g.add_node(name, fn if name == "interview" else timed(name, fn))
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", next_node, {**{a: a for a in AGENTS}, "FINISH": END})
    for agent in ("resume", "coding", "company_qa", "interview"):
        g.add_edge(agent, "supervisor")
    g.add_edge("planner", "planner_review")
    g.add_conditional_edges("planner_review", after_review, ["planner", "supervisor"])
    if checkpointer is False:
        return g.compile()
    return g.compile(checkpointer=checkpointer or default_checkpointer())
