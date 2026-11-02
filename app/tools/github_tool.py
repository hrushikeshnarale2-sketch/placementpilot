"""analyze_github tool (Part A9 #4): public repos -> recommended repos, warnings, project ideas.

Repo score = 0.3*stars_norm + 0.25*recency + 0.2*has_readme + 0.25*role_language_match
(all parts in 0..1). Responses are cached for 6 hours to stay under GitHub's rate limit
(60 requests/hour without a token, 5,000 with GITHUB_TOKEN).
"""

from datetime import UTC, datetime

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.core.cache import cached
from app.core.config import get_settings
from app.core.schemas import GitHubReport
from app.tools.common import HTTPError, request_json, tool_error

API = "https://api.github.com"
DETAIL_LIMIT = 10  # only fetch languages/README for the 10 most recently pushed repos

ROLE_LANGUAGES: dict[str, set[str]] = {
    "frontend": {"javascript", "typescript", "html", "css", "vue", "svelte", "scss"},
    "backend": {"java", "python", "go", "javascript", "typescript", "c#", "kotlin", "rust", "php", "ruby"},
    "data": {"python", "jupyter notebook", "r", "sql", "scala"},
    "ml": {"python", "jupyter notebook", "c++", "r"},
    "android": {"kotlin", "java", "dart"},
    "ios": {"swift", "objective-c", "dart"},
    "sde": {"java", "c++", "python", "go", "javascript", "typescript", "c", "c#", "kotlin", "rust"},
}

IDEAS: dict[str, str] = {
    "docker": "Containerise one of your existing projects with Docker and add a docker-compose setup.",
    "aws": "Deploy a small REST API on AWS (EC2 or Lambda) with a CI pipeline and a public demo link.",
    "sql": "Build a reporting dashboard over a normalised SQL schema with indexes and 5+ non-trivial queries.",
    "rest api": "Build a REST API with auth, pagination and tests (FastAPI or Spring Boot) and document it with OpenAPI.",
    "react": "Build a React front end with routing and state management for one of your backend projects.",
    "system design": "Build a URL shortener or rate limiter and write up the design trade-offs in the README.",
    "machine learning": "Train and deploy a small ML model with a web demo and an evaluation section in the README.",
    "data structures": "Implement an LRU cache and a trie-based autocomplete with unit tests and complexity notes.",
    "unit testing": "Add a test suite with coverage reporting and GitHub Actions CI to your best project.",
    "microservices": "Split a monolith project into two services that talk over REST or a message queue.",
}


def role_family(target_role: str | None) -> str:
    """Map a free-text role to one of the ROLE_LANGUAGES keys."""
    r = (target_role or "").lower()
    for key, words in {"frontend": ("front", "ui", "web"), "android": ("android",), "ios": ("ios",),
                       "ml": ("ml", "machine", "ai", "deep"), "data": ("data", "analyst", "analytics"),
                       "backend": ("back", "server", "api")}.items():
        if any(w in r for w in words):
            return key
    return "sde"


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token := get_settings().github_token:
        h["Authorization"] = f"Bearer {token}"
    return h


@cached()
def gh_get(path: str) -> dict | list:
    """GET a GitHub API path (cached). 404 is returned as {"error": ...} so callers can branch on it."""
    try:
        return request_json("GET", f"{API}{path}", headers=_headers())
    except HTTPError as exc:
        return {"error": str(exc), "status": exc.status}


def score_repo(repo: dict, max_stars: int, has_readme: bool, languages: dict[str, int], family: str,
               now: datetime | None = None) -> float:
    """The A9 repo score in 0..1."""
    now = now or datetime.now(UTC)
    stars_norm = repo.get("stargazers_count", 0) / max_stars if max_stars else 0.0
    pushed = datetime.fromisoformat(repo["pushed_at"].replace("Z", "+00:00")) if repo.get("pushed_at") else None
    recency = max(0.0, 1 - (now - pushed).days / 365) if pushed else 0.0
    total = sum(languages.values())
    wanted = ROLE_LANGUAGES[family]
    lang_match = sum(b for lang, b in languages.items() if lang.lower() in wanted) / total if total else 0.0
    return 0.3 * stars_norm + 0.25 * recency + 0.2 * has_readme + 0.25 * lang_match


def build_report(username: str, target_role: str | None = None, missing_skills: list[str] | None = None) -> dict:
    """Fetch the profile and repos, score them and assemble a GitHubReport (or an error dict)."""
    user = gh_get(f"/users/{username}")
    if isinstance(user, dict) and "error" in user:
        if user.get("status") == 404:
            return tool_error(f"GitHub user '{username}' not found.", "Check the spelling of the username.")
        return tool_error(f"GitHub API error: {user['error']}", "Try again later or set GITHUB_TOKEN in .env.")
    repos = gh_get(f"/users/{username}/repos?per_page=100&sort=pushed")
    if isinstance(repos, dict):
        return tool_error(f"Could not list repos: {repos.get('error')}", "Try again later or set GITHUB_TOKEN.")

    own = [r for r in repos if not r.get("fork")]
    family = role_family(target_role)
    max_stars = max((r.get("stargazers_count", 0) for r in own), default=0)
    lang_bytes: dict[str, int] = {}
    scored, warnings = [], []
    for repo in own[:DETAIL_LIMIT]:
        langs = gh_get(f"/repos/{username}/{repo['name']}/languages")
        langs = langs if isinstance(langs, dict) and "error" not in langs else {}
        readme = gh_get(f"/repos/{username}/{repo['name']}/readme")
        has_readme = not (isinstance(readme, dict) and "error" in readme)
        for lang, b in langs.items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + b
        if not has_readme:
            warnings.append(f"{repo['name']}: no README. Add one with the problem, tech stack, screenshots and how to run it.")
        if not repo.get("description"):
            warnings.append(f"{repo['name']}: no description. Add a one-line description on GitHub.")
        scored.append((score_repo(repo, max_stars, has_readme, langs, family), repo, has_readme, langs))

    if not own:
        warnings.append("No original (non-fork) public repositories. Recruiters look for your own projects.")
    scored.sort(key=lambda t: -t[0])
    total = sum(lang_bytes.values()) or 1
    top_languages = {k: round(100 * v / total, 1) for k, v in sorted(lang_bytes.items(), key=lambda kv: -kv[1])[:6]}
    recommended = [{
        "name": r["name"], "url": r.get("html_url"), "stars": r.get("stargazers_count", 0),
        "last_push": (r.get("pushed_at") or "")[:10], "score": round(s, 3),
        "why": _why(r, has_readme, langs, family),
    } for s, r, has_readme, langs in scored[:3]]
    ideas = [IDEAS[s] for s in (missing_skills or []) if s in IDEAS][:2] or [IDEAS["system design"], IDEAS["unit testing"]]
    return GitHubReport(username=username, public_repos=user.get("public_repos", len(repos)), top_languages=top_languages,
                        recommended_repos=recommended, warnings=warnings[:8], project_ideas=ideas).model_dump()


def _why(repo: dict, has_readme: bool, langs: dict[str, int], family: str) -> str:
    """One-line, factual reason for recommending a repo."""
    parts = []
    main = max(langs, key=langs.get) if langs else repo.get("language")
    if main:
        fits = main.lower() in ROLE_LANGUAGES[family]
        parts.append(f"written mainly in {main}" + (f", which fits a {family} role" if fits else ""))
    if repo.get("stargazers_count"):
        parts.append(f"{repo['stargazers_count']} star(s)")
    if repo.get("pushed_at"):
        parts.append(f"last updated {repo['pushed_at'][:10]}")
    parts.append("has a README" if has_readme else "needs a README")
    return "; ".join(parts) + "."


class GitHubArgs(BaseModel):
    username: str = Field(description="GitHub username (not the full URL)")
    target_role: str | None = Field(default=None, description="e.g. 'Backend SDE', 'Data Analyst'")
    missing_skills: list[str] = Field(default_factory=list, description="missing JD keywords from ats_score, for project ideas")


@tool("analyze_github", args_schema=GitHubArgs)
def analyze_github(username: str, target_role: str | None = None, missing_skills: list[str] | None = None) -> dict:
    """Analyse a student's public GitHub: top languages, the 2-3 repos to highlight for the target role (and why),
    missing README/description warnings, and 1-2 project ideas for skill gaps."""
    username = username.strip().rstrip("/").split("/")[-1].lstrip("@")
    if not username:
        return tool_error("Empty GitHub username.", "Ask the student for their GitHub username.")
    try:
        return build_report(username, target_role, missing_skills)
    except Exception as exc:  # noqa: BLE001
        return tool_error(f"GitHub analysis failed: {exc}", "Check the internet connection and try again.")
