"""The deploy script must upload only tracked files and never leak .env."""

from scripts.deploy_space import SPACE_HEADER, env_values, stage, tracked_files


def test_tracked_files_exclude_secrets_and_runtime_data():
    files = tracked_files()
    assert "Dockerfile" in files and "app/api/main.py" in files
    assert ".env" not in files
    assert not any(f.startswith(("data/chroma/", "data/uploads/")) and not f.endswith(".gitkeep") for f in files)


def test_stage_copies_files_and_adds_space_header(tmp_path):
    root, dest = tmp_path / "repo", tmp_path / "out"
    (root / "app").mkdir(parents=True)
    (root / "app" / "x.py").write_text("x = 1\n")
    (root / "README.md").write_text("# Title\n")
    (root / ".env").write_text("GROQ_API_KEY=secret\n")

    stage(["app/x.py", "README.md", "gone.txt"], dest, root=root)

    assert (dest / "app" / "x.py").read_text() == "x = 1\n"
    readme = (dest / "README.md").read_text()
    assert readme.startswith(SPACE_HEADER) and readme.endswith("# Title\n")
    assert "sdk: docker" in readme and "app_port: 8000" in readme
    assert not (dest / ".env").exists()


def test_env_values_returns_only_filled_keys(tmp_path):
    env = tmp_path / ".env"
    env.write_text("GROQ_API_KEY=abc\nGOOGLE_API_KEY=\nOTHER=1\n")
    assert env_values(env, ("GROQ_API_KEY", "GOOGLE_API_KEY")) == {"GROQ_API_KEY": "abc"}
    assert env_values(tmp_path / "missing.env", ("GROQ_API_KEY",)) == {}
