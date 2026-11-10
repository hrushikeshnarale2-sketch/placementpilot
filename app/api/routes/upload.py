"""Resume upload. Files stay on this machine under data/uploads/{user_id}/ (privacy rule A5)."""

import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.core.config import PROJECT_ROOT
from app.db import crud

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
async def upload_resume(user_id: Annotated[str, Form()], file: Annotated[UploadFile, File()]) -> dict:
    """Save a PDF/DOCX resume and remember it as the user's latest. The chat's resume agent reads it."""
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
    folder = UPLOAD_DIR / user_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    resume_id = crud.add_resume(user_id, str(path))
    return {"file_path": str(path), "resume_id": resume_id, "bytes": len(data)}
