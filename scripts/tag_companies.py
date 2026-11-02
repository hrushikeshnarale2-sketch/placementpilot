"""Copy market and college_tier from data/company_meta.json into each file's front-matter.

Run after adding files: python scripts/tag_companies.py
Files whose company is missing from company_meta.json are listed so you can add them.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META = json.loads((ROOT / "data" / "company_meta.json").read_text(encoding="utf-8"))


def tag_file(path: Path) -> str | None:
    """Insert or update market/college_tier lines. Returns the company if it has no metadata."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^company: (.+)$", text, re.M)
    if not m:
        return None
    company = m.group(1).strip()
    meta = META.get(company)
    if not meta:
        return company
    text = re.sub(r"^(market|college_tier): .*\n", "", text, flags=re.M)
    lines = f"market: {meta['market']}\ncollege_tier: {meta['college_tier']}\n"
    text = re.sub(r"^(company: .+\n)", r"\1" + lines, text, count=1, flags=re.M)
    path.write_text(text, encoding="utf-8")
    return None


def main() -> None:
    missing = set()
    for folder in ("experience", "jd"):
        for path in sorted((ROOT / "data" / "raw" / folder).glob("*.md")):
            company = tag_file(path)
            if company:
                missing.add(company)
    if missing:
        print("No metadata for:", ", ".join(sorted(missing)))
    print("Tagged files in data/raw/experience and data/raw/jd")


if __name__ == "__main__":
    main()
