"""Refresh token management."""
from __future__ import annotations

import secrets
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
    refresh_store(refresh_id, str(user.id), ttl)
    return access, refresh_id


def rotate_refresh(refresh_id: str, role: str) -> tuple[str, str, uuid.UUID] | None:
    user_id = refresh_get(refresh_id)
    if not user_id:
        return None
    refresh_revoke(refresh_id)
    try:
        uid = uuid.UUID(user_id)
    except ValueError:
        return None
    access = create_access_token({"sub": user_id, "role": role})
    new_refresh = secrets.token_urlsafe(32)
    ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    refresh_store(new_refresh, user_id, ttl)
    return access, new_refresh, uid


def revoke_refresh(refresh_id: str) -> None:
    refresh_revoke(refresh_id)
