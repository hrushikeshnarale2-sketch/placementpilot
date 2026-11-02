"""Ask the Company Q&A chain from the command line.

    python scripts/ask.py "What is Amazon's SDE interview process?"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.logging import setup_logging  # noqa: E402
from app.rag.chains import answer_with_citations  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python scripts/ask.py "your question"')
        sys.exit(1)
    setup_logging()
    result = answer_with_citations(" ".join(sys.argv[1:]))
    print(result["answer"])
    print("\nSources:")
    for c in result["citations"]:
        print(f"  [{c['n']}] {c['title']} - {c['source_url']}")
    if result.get("low_confidence"):
        print("\n(low confidence: not enough matching interview data)")
    print(f"\nFilters used: {result.get('filters_used')}")


if __name__ == "__main__":
    main()
