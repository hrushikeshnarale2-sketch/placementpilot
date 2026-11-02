import httpx
import respx

from app.tools.github_tool import analyze_github, role_family, score_repo

API = "https://api.github.com"
REPOS = [
    {"name": "shop-api", "fork": False, "stargazers_count": 10, "pushed_at": "2026-10-01T00:00:00Z",
     "description": "E-commerce API", "html_url": "https://github.com/asha/shop-api", "language": "Java"},
    {"name": "notes", "fork": False, "stargazers_count": 0, "pushed_at": "2023-01-01T00:00:00Z",
     "description": None, "html_url": "https://github.com/asha/notes", "language": "HTML"},
    {"name": "forked-lib", "fork": True, "stargazers_count": 999, "pushed_at": "2026-10-01T00:00:00Z"},
]


def _mock_profile():
    respx.get(f"{API}/users/asha").mock(return_value=httpx.Response(200, json={"login": "asha", "public_repos": 3}))
    respx.get(f"{API}/users/asha/repos").mock(return_value=httpx.Response(200, json=REPOS))
    respx.get(f"{API}/repos/asha/shop-api/languages").mock(return_value=httpx.Response(200, json={"Java": 9000, "HTML": 1000}))
    respx.get(f"{API}/repos/asha/notes/languages").mock(return_value=httpx.Response(200, json={"HTML": 500}))
    respx.get(f"{API}/repos/asha/shop-api/readme").mock(return_value=httpx.Response(200, json={"name": "README.md"}))
    respx.get(f"{API}/repos/asha/notes/readme").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))


@respx.mock
def test_analyze_github_success():
    _mock_profile()
    out = analyze_github.invoke({"username": "https://github.com/asha/", "target_role": "Backend SDE",
                                 "missing_skills": ["docker"]})
    assert out["recommended_repos"][0]["name"] == "shop-api"
    assert all(r["name"] != "forked-lib" for r in out["recommended_repos"])
    assert any("notes: no README" in w for w in out["warnings"])
    assert any("notes: no description" in w for w in out["warnings"])
    assert out["top_languages"]["Java"] > out["top_languages"]["HTML"]
    assert "Docker" in out["project_ideas"][0]


@respx.mock
def test_analyze_github_user_not_found():
    respx.get(f"{API}/users/ghost").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    out = analyze_github.invoke({"username": "ghost"})
    assert "not found" in out["error"] and out["hint"]


@respx.mock
def test_analyze_github_api_failure_is_retried_then_reported():
    route = respx.get(f"{API}/users/asha").mock(return_value=httpx.Response(503))
    out = analyze_github.invoke({"username": "asha"})
    assert "error" in out and route.call_count == 3  # 1 try + 2 retries


def test_empty_username():
    assert "error" in analyze_github.invoke({"username": "  "})


def test_score_and_role_family():
    from datetime import UTC, datetime

    repo = {"stargazers_count": 5, "pushed_at": "2026-11-01T00:00:00Z"}
    s = score_repo(repo, 5, True, {"Python": 100}, "data", now=datetime(2026, 11, 2, tzinfo=UTC))
    assert 0.99 < s <= 1.0
    assert role_family("Data Analyst") == "data" and role_family("SDE") == "sde"
