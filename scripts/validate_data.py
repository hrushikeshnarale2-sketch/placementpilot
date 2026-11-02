"""Validate knowledge-base files and print a companies x doc_type coverage table.

Checks every Markdown file under data/raw/<doc_type>/ (and data/raw/_samples/<doc_type>/
unless --exclude-samples) for required front-matter fields and valid values.

Run: python scripts/validate_data.py [--exclude-samples]
Exit code is 1 if any file has errors (warnings do not fail the run).
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import frontmatter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.topics import normalize_topic

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DOC_TYPES = ["experience", "jd", "cs_notes", "dsa", "hr"]

REQUIRED: dict[str, list[str]] = {
    "experience": ["doc_type", "company", "role", "year", "offer", "rounds", "topic_tags", "source_url"],
    "jd": ["doc_type", "company", "role", "year", "source_url"],
    "cs_notes": ["doc_type", "subject", "topic_tags", "source_url"],
    "dsa": ["doc_type", "topic_tags", "source_url"],
    "hr": ["doc_type", "topic_tags", "source_url"],
}
OFFER_VALUES = {"selected", "rejected", "unknown"}
MARKETS = {"india", "international"}
TIERS = {"tier1", "tier2-3", "all"}
ROUND_VALUES = {"oa", "aptitude", "coding", "technical", "managerial", "communication", "group discussion", "hr"}


def load_aliases() -> tuple[dict[str, str], set[str]]:
    """Return (alias -> canonical company, set of canonical names)."""
    aliases = json.loads((ROOT / "data" / "company_aliases.json").read_text(encoding="utf-8"))
    return aliases, set(aliases.values())


def find_files(exclude_samples: bool) -> list[tuple[str, Path]]:
    """List (folder doc_type, path) for every Markdown file to check."""
    bases = [RAW] if exclude_samples else [RAW, RAW / "_samples"]
    return [(dt, p) for base in bases for dt in DOC_TYPES for p in sorted((base / dt).rglob("*.md"))]


def check_file(folder_type: str, path: Path, canonical: set[str]) -> tuple[dict, list[str], list[str]]:
    """Return (metadata, errors, warnings) for one file."""
    errors, warnings = [], []
    try:
        post = frontmatter.load(path)
    except Exception as exc:  # malformed YAML should be reported, not crash the run
        return {}, [f"cannot parse front-matter: {exc}"], []
    meta = post.metadata
    for field in REQUIRED[folder_type]:
        if field == "year" and meta.get("generic"):
            continue  # generic JDs from job-posting datasets carry no posting year
        if field not in meta or meta[field] in (None, "", []):
            errors.append(f"missing field '{field}'")
    if meta.get("doc_type") and meta["doc_type"] != folder_type:
        errors.append(f"doc_type '{meta['doc_type']}' does not match folder '{folder_type}'")
    if "year" in meta and not (isinstance(meta["year"], int) and 2015 <= meta["year"] <= 2030):
        errors.append(f"year must be an integer 2015-2030, got {meta['year']!r}")
    if folder_type == "experience":
        if meta.get("offer") not in OFFER_VALUES:
            errors.append(f"offer must be one of {sorted(OFFER_VALUES)}")
        bad_rounds = [r for r in meta.get("rounds") or [] if str(r).lower() not in ROUND_VALUES]
        if bad_rounds:
            warnings.append(f"unusual round names {bad_rounds}")
        if "## " not in post.content:
            errors.append("no '## Round' headings; ingestion chunks experiences by round")
    if folder_type in ("experience", "jd"):
        if meta.get("market") not in MARKETS:
            warnings.append("market missing or invalid (run scripts/tag_companies.py)")
        if meta.get("college_tier") not in TIERS:
            warnings.append("college_tier missing or invalid (run scripts/tag_companies.py)")
    company = meta.get("company")
    if company and company not in canonical:
        warnings.append(f"company '{company}' not in company_aliases.json values (add it there)")
    tags = meta.get("topic_tags") or []
    if not isinstance(tags, list):
        errors.append("topic_tags must be a list, e.g. [arrays, dp]")
    elif folder_type != "cs_notes":  # cs_notes may use finer sub-topics (e.g. "deadlock")
        unknown = [t for t in tags if normalize_topic(str(t)) is None]
        if unknown:
            warnings.append(f"unknown topic tags {unknown} (see app/core/topics.py)")
    if not post.content.strip():
        errors.append("file has no body text")
    return meta, errors, warnings


def print_coverage(coverage: dict[str, dict[str, int]]) -> None:
    """Print companies x doc_type counts for company-specific doc types."""
    cols = ["experience", "jd"]
    width = max([len("Company")] + [len(c) for c in coverage]) + 2
    print("\nCoverage (company-specific documents)")
    print("Company".ljust(width) + "".join(c.rjust(12) for c in cols))
    for company in sorted(coverage):
        print(company.ljust(width) + "".join(str(coverage[company].get(c, 0)).rjust(12) for c in cols))


def print_market_split(files: list[tuple[str, Path]]) -> None:
    """Print how many companies are Indian vs international and by college tier."""
    seen: dict[str, tuple[str, str]] = {}
    for folder_type, path in files:
        if folder_type != "experience":
            continue
        meta = frontmatter.load(path).metadata
        if meta.get("company"):
            seen[meta["company"]] = (str(meta.get("market")), str(meta.get("college_tier")))
    if not seen:
        return
    n = len(seen)
    india = sum(1 for m, _ in seen.values() if m == "india")
    print(f"\nCompanies: {n} (india {india} = {100 * india // n}%, international {n - india})")
    for tier in sorted(TIERS):
        print(f"  {tier}: {sum(1 for _, t in seen.values() if t == tier)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exclude-samples", action="store_true", help="skip data/raw/_samples/")
    args = parser.parse_args()

    _, canonical = load_aliases()
    files = find_files(args.exclude_samples)
    if not files:
        print("No knowledge-base files found. Add files under data/raw/<doc_type>/ (see data/raw/_templates/).")
        return 1

    coverage: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    per_type: dict[str, int] = defaultdict(int)
    n_err = n_warn = 0
    for folder_type, path in files:
        meta, errors, warnings = check_file(folder_type, path, canonical)
        rel = path.relative_to(ROOT)
        for e in errors:
            print(f"ERROR   {rel}: {e}")
        for w in warnings:
            print(f"WARNING {rel}: {w}")
        n_err += len(errors)
        n_warn += len(warnings)
        per_type[folder_type] += 1
        if meta.get("company"):
            coverage[meta["company"]][folder_type] += 1

    print(f"\nChecked {len(files)} files: " + ", ".join(f"{dt}={per_type[dt]}" for dt in DOC_TYPES))
    print_coverage(coverage)
    print_market_split(files)
    print(f"\n{n_err} errors, {n_warn} warnings")
    return 1 if n_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
