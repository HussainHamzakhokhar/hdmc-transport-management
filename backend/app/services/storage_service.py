"""Object storage abstraction — local disk (dev/Docker) or Cloudinary
(required on Vercel, where the filesystem is ephemeral per-invocation).

Every storage_key is prefixed with its backend ("cloudinary:" or "local:")
so get_signed_url()/delete() dispatch correctly per-record even if the
active backend changes after some files were already uploaded."""
from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

from app.config import settings

ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}

# What the first bytes of each allowed type must look like. A file renamed to
# ".pdf" (say an .html or .exe) is rejected however it's named.
_MAGIC = {
    "pdf": (b"%PDF-",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
}
LINK_TTL_SECONDS = 3600


def _safe_filename(name: str) -> str:
    """Display name only: no folders, control characters or odd symbols."""
    base = Path(name.replace("\\", "/")).name
    cleaned = "".join(c if (c.isalnum() or c in " ._-()") else "_" for c in base).strip(" .")
    return (cleaned or "file")[:120]

# The cloudinary SDK reads CLOUDINARY_URL from the process environment only
# once, the first time the `cloudinary` package is imported anywhere (it
# self-configures a module-level singleton at import time) — a later
# cloudinary.config() call with no args does NOT re-parse it. pydantic-
# settings reads our .env file into its own Settings object without
# exporting values back to os.environ, so this must run — before any
# `import cloudinary` anywhere in this process — or the SDK silently
# initializes with no credentials.
if settings.CLOUDINARY_URL:
    os.environ.setdefault("CLOUDINARY_URL", settings.CLOUDINARY_URL)


def _ensure_cloudinary():
    import cloudinary

    if not cloudinary.config().api_key:
        cloudinary.config()


class StorageService:
    """Picks Cloudinary when CLOUDINARY_URL is configured, local disk otherwise."""

    def __init__(self, base_path: Optional[str] = None):
        self.base_path = Path(base_path or settings.STORAGE_PATH)

    @property
    def use_cloudinary(self) -> bool:
        return bool(settings.CLOUDINARY_URL)

    def _trip_dir(self, trip_id: uuid.UUID) -> Path:
        d = self.base_path / "documents" / str(trip_id)
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def upload(self, trip_id: uuid.UUID, file: UploadFile) -> dict:
        if not file.filename or "." not in file.filename:
            raise HTTPException(status_code=400, detail="Invalid file name")
        filename = _safe_filename(file.filename)
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=400, detail="Only PDF, JPG and PNG files are allowed")

        max_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        content = await file.read(max_size + 1)  # never read more than the limit
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail=f"File too large (max {settings.MAX_FILE_SIZE_MB} MB)")
        if not content.startswith(_MAGIC[ext]):
            raise HTTPException(status_code=400, detail="This file is not a real PDF / JPG / PNG")

        if self.use_cloudinary:
            return self._upload_cloudinary(trip_id, filename, ext, content)
        return self._upload_local(trip_id, filename, ext, content)

    def _upload_local(self, trip_id: uuid.UUID, filename: str, ext: str, content: bytes) -> dict:
        stored_name = f"{uuid.uuid4()}.{ext}"  # never a user-chosen path
        dest = self._trip_dir(trip_id) / stored_name
        dest.write_bytes(content)
        return {
            "original_filename": filename,
            "stored_filename": stored_name,
            "storage_key": f"local:{dest.relative_to(self.base_path)}",
            "file_type": ext,
            "file_size_bytes": len(content),
        }

    def _upload_cloudinary(self, trip_id: uuid.UUID, filename: str, ext: str, content: bytes) -> dict:
        import cloudinary.uploader

        _ensure_cloudinary()
        resource_type = "image" if ext in IMAGE_EXTENSIONS else "raw"
        public_id = f"hdmc/documents/{trip_id}/{uuid.uuid4()}"
        if resource_type == "raw":
            public_id += f".{ext}"  # raw files keep their extension in the id
        # "authenticated" = not reachable by plain URL; only through the
        # signed, expiring links made in get_signed_url().
        cloudinary.uploader.upload(
            content,
            public_id=public_id,
            resource_type=resource_type,
            type="authenticated",
            overwrite=False,
        )
        return {
            "original_filename": filename,
            "stored_filename": f"{public_id}.{ext}",
            "storage_key": f"cloudinary-auth:{resource_type}:{ext}:{public_id}",
            "file_type": ext,
            "file_size_bytes": len(content),
        }

    def get_signed_url(self, storage_key: str, expires_seconds: int = LINK_TTL_SECONDS) -> str:
        if storage_key.startswith("cloudinary-auth:"):
            import cloudinary.utils

            _ensure_cloudinary()
            _, resource_type, ext, public_id = storage_key.split(":", 3)
            return cloudinary.utils.private_download_url(
                public_id,
                "" if resource_type == "raw" else ext,
                resource_type=resource_type,
                type="authenticated",
                expires_at=int(time.time()) + expires_seconds,
            )
        if storage_key.startswith("cloudinary:"):
            # Uploaded before 2026-11-24: public but unguessable link.
            import cloudinary.utils

            _ensure_cloudinary()
            _, resource_type, public_id = storage_key.split(":", 2)
            url, _ = cloudinary.utils.cloudinary_url(
                public_id, resource_type=resource_type, secure=True
            )
            return url

        key = storage_key.removeprefix("local:")
        expires = int(time.time()) + expires_seconds
        sig = hmac.new(
            settings.SECRET_KEY.encode(),
            f"{key}:{expires}".encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"/api/v1/files/download?key={key}&expires={expires}&sig={sig}"

    def verify_signed_url(self, storage_key: str, expires: int, sig: str) -> bool:
        if int(time.time()) > expires:
            return False
        expected = hmac.new(
            settings.SECRET_KEY.encode(),
            f"{storage_key}:{expires}".encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, sig)

    def delete(self, storage_key: str) -> None:
        if storage_key.startswith("cloudinary-auth:"):
            import cloudinary.uploader

            _ensure_cloudinary()
            _, resource_type, _ext, public_id = storage_key.split(":", 3)
            cloudinary.uploader.destroy(public_id, resource_type=resource_type, type="authenticated")
            return
        if storage_key.startswith("cloudinary:"):
            import cloudinary.uploader

            _ensure_cloudinary()
            _, resource_type, public_id = storage_key.split(":", 2)
            cloudinary.uploader.destroy(public_id, resource_type=resource_type)
            return

        path = self.base_path / storage_key.removeprefix("local:")
        if path.exists():
            path.unlink()

    def resolve_path(self, storage_key: str) -> Path:
        base = self.base_path.resolve()
        path = (base / storage_key.removeprefix("local:")).resolve()
        if base not in path.parents:
            raise HTTPException(status_code=404, detail="File not found")
        return path


storage_service = StorageService()
