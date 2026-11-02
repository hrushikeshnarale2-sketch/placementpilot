"""Turn job-posting CSVs into generic, role-level JD files for the knowledge base.

    python scripts/import_jd_csv.py path/to/job_title_des.csv path/to/data.csv [--per-role 12]

The CSVs have a job title and a description but no company names, so the JDs are
stored as company "Generic". They are used when no company-specific JD exists
(e.g. "score my resume for a Data Analyst role"). The script also writes
data/role_skills.json: for each role, how often each known skill appears across ALL
postings, which the resume agent can quote as market demand.

EMSCAD-style files (with a `fraudulent` column) are filtered to genuine entry-level and
internship IT/engineering postings, which suit campus placements.

Selection per role is deterministic: postings of reasonable length, duplicates removed,
Indian postings (rupee salaries, Indian cities) first, then the most skill-rich.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.keywords import vocab_keywords  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "raw" / "jd" / "generic"
SKILLS_PATH = ROOT / "data" / "role_skills.json"
INDIA_MARKERS = re.compile(r"₹|\binr\b|\blpa\b|india|bangalore|bengaluru|pune|hyderabad|chennai|noida|gurgaon|gurugram|mumbai|"
                           r"kolkata|ahmedabad|indore|jaipur|kochi|coimbatore|chandigarh", re.I)
MIN_CHARS, MAX_CHARS = 400, 6000
FRESHER_SLOTS = 4

# Where each CSV comes from, so every JD file cites its dataset (licences are not stated on Kaggle,
# so the raw CSVs are kept out of git).
DATASET_URLS = {
    "job_title_des.csv": "https://www.kaggle.com/datasets/kshitizregmi/jobs-and-job-description",
    "data.csv": "https://www.kaggle.com/datasets/shivamashokgupta/job-description",
    "fake_job_postings.csv": "https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction",
}

# Raw title -> canonical role. Titles not matched here are skipped.
ROLE_RULES: list[tuple[str, str]] = [
    (r"business (intelligence|analyst)|\bbi analyst", "Business Analyst"),
    (r"data analyst|reporting analyst|analytics analyst|data .*analyst", "Data Analyst"),
    (r"machine learning|\bml\b", "Machine Learning Engineer"),
    (r"devops", "DevOps Engineer"),
    (r"full ?stack", "Full Stack Developer"),
    (r"back ?end|node ?js|django|php", "Backend Developer"),
    (r"javascript|front ?end|react|wordpress", "Frontend Developer"),
    (r"java developer", "Java Developer"),
    (r"ios|flutter|android", "Mobile Developer"),
    (r"database administrator|\bdba\b", "Database Administrator"),
    (r"network administrator", "Network Administrator"),
    (r"software engineer|software developer", "Software Engineer"),
]


def canonical_role(title: str) -> str | None:
    t = str(title).lower()
    for pattern, role in ROLE_RULES:
        if re.search(pattern, t):
            return role
    return None


def load_emscad(df: pd.DataFrame, source: str) -> pd.DataFrame:
    """The EMSCAD "real or fake" postings: keep genuine entry-level / internship IT and engineering jobs only."""
    keep = (df["fraudulent"] == 0) & df["required_experience"].isin(["Entry level", "Internship"]) \
        & df["function"].isin(["Information Technology", "Engineering"])
    df = df[keep]
    text = ("Location: " + df["location"].fillna("not stated") + "\n\n" + df["description"].fillna("")
            + "\n\nRequirements:\n" + df["requirements"].fillna("not stated"))
    return pd.DataFrame({"title": df["title"].astype(str), "description": text, "source": source,
                         "level": df["required_experience"].str.lower()})


def load_csv(path: Path) -> pd.DataFrame:
    """Read a CSV and return columns [title, description, source, level]."""
    df = pd.read_csv(path)
    if "fraudulent" in df.columns:
        return load_emscad(df, path.name)
    title = next(c for c in df.columns if "title" in c.lower())
    desc = next(c for c in df.columns if "desc" in c.lower())
    return pd.DataFrame({"title": df[title].astype(str), "description": df[desc].astype(str), "source": path.name,
                         "level": ""})


def clean(text: str) -> str:
    text = re.sub(r"\r", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def select(df: pd.DataFrame, per_role: int) -> pd.DataFrame:
    df = df.assign(role=df["title"].map(canonical_role), description=df["description"].map(clean)).dropna(subset=["role"])
    df = df[df["description"].str.len().between(MIN_CHARS, MAX_CHARS)]
    df = df.assign(key=df["description"].str.lower().str[:200]).drop_duplicates("key")
    df = df.assign(india=df["description"].str.contains(INDIA_MARKERS), fresher=df["level"].fillna("") != "",
                   n_skills=df["description"].map(lambda d: len(vocab_keywords(d))))
    # India first, then fresher-level postings, then the most skill-rich.
    df = df.sort_values(["role", "india", "fresher", "n_skills", "key"], ascending=[True, False, False, False, True])
    # Reserve a few slots per role for entry-level/internship postings (the target audience is freshers).
    fresher = df[df["fresher"]].groupby("role", group_keys=False).head(FRESHER_SLOTS)
    rest = df.drop(fresher.index).groupby("role", group_keys=False).head(per_role)
    picked = pd.concat([fresher, rest])
    picked = picked.sort_values(["role", "fresher", "india"], ascending=[True, False, False], kind="stable")
    return picked.groupby("role", group_keys=False).head(per_role)


def role_skills(df: pd.DataFrame) -> dict:
    """role -> {postings, skills: {skill: share of postings mentioning it}} over all postings."""
    df = df.assign(role=df["title"].map(canonical_role)).dropna(subset=["role"])
    out = {}
    for role, group in df.groupby("role"):
        counts: dict[str, int] = {}
        for d in group["description"]:
            for kw in set(vocab_keywords(d, limit=60)):
                counts[kw] = counts.get(kw, 0) + 1
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:25]
        out[role] = {"postings": len(group), "skills": {k: round(v / len(group), 3) for k, v in top}}
    return out


def write_file(row: pd.Series, index: int) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "_", row["role"].lower()).strip("_")
    digest = hashlib.sha1(row["description"].encode()).hexdigest()[:8]
    path = OUT_DIR / f"{slug}_{index:02d}_{digest}.md"
    fm = ["---", "doc_type: jd", "company: Generic", f"market: {'india' if row['india'] else 'international'}",
          "college_tier: all", f"role: {row['role']}", f"original_title: {json.dumps(row['title'])}",
          f"source_url: {DATASET_URLS.get(row['source'], 'dataset:' + row['source'])}", "generic: true"]
    if row.get("level"):
        fm.append(f"level: {row['level']}")
    fm += ["---", ""]
    body = [f"# {row['role']} — generic job description ({row['title']})", "",
            "> Real job posting from an uploaded dataset; employer name not included.", "", row["description"], ""]
    path.write_text("\n".join(fm + body), encoding="utf-8")
    return path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("csv", nargs="+", type=Path)
    p.add_argument("--per-role", type=int, default=12)
    a = p.parse_args()
    df = pd.concat([load_csv(c) for c in a.csv], ignore_index=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.md"):
        old.unlink()
    chosen = select(df, a.per_role)
    for _role, group in chosen.groupby("role"):
        for i, (_, row) in enumerate(group.iterrows(), start=1):
            write_file(row, i)
    SKILLS_PATH.write_text(json.dumps(role_skills(df), indent=2), encoding="utf-8")
    print(f"Read {len(df)} postings; wrote {len(chosen)} JD files to {OUT_DIR.relative_to(ROOT)}")
    print(chosen.groupby("role")["india"].agg(["count", "sum"]).rename(columns={"sum": "india"}).to_string())
    print(f"Skill demand per role -> {SKILLS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
