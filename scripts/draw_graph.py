"""Export the LangGraph diagram as Mermaid (for the README):  python scripts/draw_graph.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.graph.builder import build_graph  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "graph.mmd"

if __name__ == "__main__":
    mermaid = build_graph(checkpointer=False).get_graph(xray=True).draw_mermaid()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(mermaid, encoding="utf-8")
    sys.stdout.write(f"Wrote {OUT}\n")
