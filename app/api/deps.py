"""Shared objects for the API: one compiled graph per process (overridable in tests)."""

from functools import lru_cache


@lru_cache
def _graph():
    from app.graph.builder import build_graph

    return build_graph()


def get_graph():
    """FastAPI dependency returning the compiled PlacementPilot graph (with its SQLite checkpointer)."""
    return _graph()
