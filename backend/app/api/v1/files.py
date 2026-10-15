"""Signed file download endpoint."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from app.services.storage_service import storage_service

router = APIRouter(prefix="/files", tags=["Files"])


@router.get("/download")
def download_file(
    key: str = Query(...),
    expires: int = Query(...),
    sig: str = Query(...),
):
    if not storage_service.verify_signed_url(key, expires, sig):
        raise HTTPException(status_code=403, detail="Invalid or expired link")
    path = storage_service.resolve_path(key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path)
