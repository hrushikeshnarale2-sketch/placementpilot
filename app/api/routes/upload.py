"""Resume upload. Files stay on this machine under data/uploads/{user_id}/ (privacy rule A5)."""

import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api import auth
from app.core.config import PROJECT_ROOT
from app.core.guard import document_injection
from app.db import crud
from app.tools.resume_tools import extract_text

router = APIRouter(tags=["resume"])
UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"
ALLOWED = {".pdf", ".docx"}
MAX_BYTES = 5 * 1024 * 1024
USER_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def safe_name(filename: str) -> str:
    """Keep only a plain file name (no folders), so uploads cannot escape the user's directory."""
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(filename or "resume").name).strip("._") or "resume"
    return name[:100]


@router.post("/upload/resume")
async def upload_resume(user_id: Annotated[str, Form()], file: Annotated[UploadFile, File()],
                        account: dict | None = auth.Account) -> dict:
    """Save a PDF/DOCX resume and remember it as the user's latest. The chat's resume agent reads it."""
    auth.own(account, user_id)
    if not USER_ID.match(user_id):
        raise HTTPException(400, "user_id may only contain letters, digits, '.', '_' and '-'.")
    name = safe_name(file.filename or "")
    if Path(name).suffix.lower() not in ALLOWED:
        raise HTTPException(400, "Upload a .pdf or .docx file.")
    data = await file.read()
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Resume files must be under 5 MB.")
    if not real_type_matches(data, Path(name).suffix.lower()):
        raise HTTPException(400, "The file's contents don't match its extension. Upload a real PDF or DOCX.")
    folder = UPLOAD_DIR / user_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    try:
        text, pages = extract_text(str(path))
    except ValueError as exc:  # too many pages
        path.unlink(missing_ok=True)
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - corrupt or encrypted file
        path.unlink(missing_ok=True)
        raise HTTPException(400, "The file could not be read. Export it again as PDF or DOCX.") from exc
    resume_id = crud.add_resume(user_id, str(path))
    out = {"file_path": str(path), "resume_id": resume_id, "bytes": len(data), "pages": pages}
    if planted := document_injection(text):
        # Kept (the text is fenced as data and the score is computed in Python) but the student is told.
        out["warning"] = ("Your resume contains text that gives instructions to AI tools "
                          f"(\"{planted}\"). PlacementPilot ignores it, but many real ATS systems reject such resumes.")
        try:
            crud.add_guard_event(user_id, "resume_injection", planted)
        except Exception:  # noqa: BLE001
            pass
    return out


def real_type_matches(data: bytes, suffix: str) -> bool:
    """Check the file's first bytes, not just its name: PDFs start with %PDF, DOCX files are ZIPs with word/document.xml."""
    if suffix == ".pdf":
        return data[:1024].lstrip().startswith(b"%PDF")
    if suffix == ".docx":
        import io
        import zipfile

        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                return "word/document.xml" in z.namelist()
        except zipfile.BadZipFile:
            return False
    return False
