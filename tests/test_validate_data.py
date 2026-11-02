"""The validator must accept the bundled samples and reject broken files."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_data  # noqa: E402


def test_samples_have_no_errors():
    _, canonical = validate_data.load_aliases()
    files = validate_data.find_files(exclude_samples=False)
    assert len(files) >= 44
    for folder_type, path in files:
        _, errors, _ = validate_data.check_file(folder_type, path, canonical)
        assert errors == [], f"{path}: {errors}"


def test_broken_experience_is_rejected(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text("---\ndoc_type: experience\ncompany: Amazon\nyear: twenty\noffer: maybe\n---\nno rounds\n")
    _, errors, _ = validate_data.check_file("experience", bad, {"Amazon"})
    joined = " ".join(errors)
    assert "missing field 'role'" in joined
    assert "year must be" in joined
    assert "offer must be" in joined
    assert "no '## Round' headings" in joined
