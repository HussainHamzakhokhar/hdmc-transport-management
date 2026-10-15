"""Secure local file storage utilities."""
import os
import uuid
import mimetypes
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

from app.config import settings

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
MAX_SIZE = settings.MAX_FILE_SIZE_MB * 1024 * 1024


def _validate_upload(file: UploadFile) -> str:
    """Validate file type and return the extension."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="File has no name")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext}' not allowed. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )
    return ext


async def save_upload(file: UploadFile, subfolder: str = "documents") -> dict:
    """
    Save an uploaded file to local storage.

    Returns a dict with: original_filename, stored_filename, file_path, file_type, file_size_bytes
    """
    ext = _validate_upload(file)
    dest_dir = Path(settings.UPLOAD_DIR) / subfolder
    dest_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4()}.{ext}"
    dest_path = dest_dir / stored_name

    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB} MB",
        )

    with open(dest_path, "wb") as f:
        f.write(content)

    return {
        "original_filename": file.filename,
        "stored_filename": stored_name,
        "file_path": str(dest_path),
        "file_type": ext,
        "file_size_bytes": len(content),
    }
