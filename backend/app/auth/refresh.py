"""Refresh token management."""
from __future__ import annotations

import secrets
import time
import uuid
from datetime import timedelta

from app.auth.jwt import create_access_token
from app.config import settings
from app.core.redis_client import refresh_get, refresh_revoke, refresh_store
from app.models.user import User


REFRESH_COOKIE = "hdmc_refresh_token"


def issue_token_pair(user: User) -> tuple[str, str]:
    """Return (access_token, refresh_token_id)."""
    access = create_access_token({"sub": str(user.id), "role": user.role.value})
    refresh_id = secrets.token_urlsafe(32)
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    refresh_store(refresh_id, _value(str(user.id)), ttl)
    return access, refresh_id


def _value(user_id: str) -> str:
    return f"{user_id}|{int(time.time())}"


def read_refresh(refresh_id: str) -> tuple[str, int] | None:
    """(user_id, issued_at) for a live refresh token, else None."""
    raw = refresh_get(refresh_id)
    if not raw:
        return None
    user_id, _, issued = raw.partition("|")
    return user_id, int(issued or 0)


def rotate_refresh(refresh_id: str, role: str) -> tuple[str, str, uuid.UUID] | None:
    found = read_refresh(refresh_id)
    if not found:
        return None
    user_id = found[0]
    refresh_revoke(refresh_id)
    try:
        uid = uuid.UUID(user_id)
    except ValueError:
        return None
    access = create_access_token({"sub": user_id, "role": role})
    new_refresh = secrets.token_urlsafe(32)
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    refresh_store(new_refresh, _value(user_id), ttl)
    return access, new_refresh, uid


def revoke_refresh(refresh_id: str) -> None:
    refresh_revoke(refresh_id)
