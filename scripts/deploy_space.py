"""Publish PlacementPilot to a Hugging Face Space (free Docker hosting).

    hf auth login                                        # once, paste a token with write access
    python scripts/deploy_space.py <user>/placementpilot --set-secrets

Only files tracked by git are uploaded, so `.env`, uploads and local databases never leave
your machine. `--set-secrets` copies the API keys from your local `.env` into the Space's
encrypted secrets; without it, add GROQ_API_KEY by hand under Settings -> Variables and secrets.
"""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The Space reads its settings from this block at the top of README.md.
SPACE_HEADER = """---
title: PlacementPilot
emoji: 🧭
colorFrom: red
colorTo: gray
sdk: docker
app_port: 8000
pinned: false
---

"""

SECRET_KEYS = ("GROQ_API_KEY", "GOOGLE_API_KEY", "GITHUB_TOKEN", "LANGSMITH_API_KEY", "TEACHER_CODE",
               "ADZUNA_APP_ID", "ADZUNA_APP_KEY", "CALENDARIFIC_API_KEY", "PROXY_SECRET",
               "SMTP_USER", "SMTP_PASSWORD", "BREVO_API_KEY")
VARIABLE_KEYS = ("LLM_PROVIDER", "LLM_MODEL", "LLM_MODEL_ROUTER", "LLM_MODEL_JUDGE", "LLM_MODEL_CHEAP",
                 "SMTP_HOST", "SMTP_PORT", "MAIL_FROM")
# Always set on the public site, whatever the local .env says: HTTPS-only login cookie, logins on, no API docs.
PUBLIC_SETTINGS = {"COOKIE_SECURE": "true", "AUTH_REQUIRED": "true", "DOCS_ENABLED": "false"}


def tracked_files(root: Path = ROOT) -> list[str]:
    """Paths git tracks, relative to the repo root (this is what keeps secrets out of the upload)."""
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
    return [line for line in out.stdout.splitlines() if line]


def stage(files: list[str], dest: Path, root: Path = ROOT) -> Path:
    """Copy the tracked files into `dest` and give README.md the Space header."""
    for rel in files:
        src = root / rel
        if not src.is_file():  # deleted locally but not yet committed
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    readme = dest / "README.md"
    body = readme.read_text(encoding="utf-8") if readme.exists() else "# PlacementPilot\n"
    readme.write_text(SPACE_HEADER + body, encoding="utf-8")
    return dest


def env_values(path: Path, keys: tuple[str, ...]) -> dict[str, str]:
    """The non-empty values for `keys` from a .env file ({} if the file is missing)."""
    if not path.exists():
        return {}
    from dotenv import dotenv_values

    values = dotenv_values(path)
    return {k: v for k in keys if (v := (values.get(k) or "").strip())}


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy PlacementPilot to a Hugging Face Space.")
    parser.add_argument("space", help="Space id, e.g. your-username/placementpilot")
    parser.add_argument("--private", action="store_true", help="only you can open the Space")
    parser.add_argument("--set-secrets", action="store_true", help="copy API keys from .env to the Space")
    parser.add_argument("--dry-run", action="store_true", help="stage the files and stop before uploading")
    args = parser.parse_args()

    files = tracked_files()
    with tempfile.TemporaryDirectory() as tmp:
        folder = stage(files, Path(tmp))
        count = sum(1 for p in folder.rglob("*") if p.is_file())
        print(f"Staged {count} tracked files.")
        if args.dry_run:
            print("Dry run: nothing uploaded.")
            return

        from huggingface_hub import HfApi

        api = HfApi()
        api.create_repo(args.space, repo_type="space", space_sdk="docker", private=args.private, exist_ok=True)
        if args.set_secrets:
            secrets = env_values(ROOT / ".env", SECRET_KEYS)
            for key, value in secrets.items():
                api.add_space_secret(args.space, key, value)
            for key, value in env_values(ROOT / ".env", VARIABLE_KEYS).items():
                api.add_space_variable(args.space, key, value)
            print("Secrets set:", ", ".join(secrets) or "none found in .env")
        for key, value in PUBLIC_SETTINGS.items():
            api.add_space_variable(args.space, key, value)
        api.upload_folder(repo_id=args.space, repo_type="space", folder_path=folder,
                          commit_message="Deploy PlacementPilot", delete_patterns="*")

    print(f"Uploaded. Build log and site: https://huggingface.co/spaces/{args.space}")


if __name__ == "__main__":
    main()
