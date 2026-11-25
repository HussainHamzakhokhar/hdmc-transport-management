"""Live updates without websockets (Vercel functions can't hold a socket open).

Every successful write request bumps one global "data version". Open screens
poll GET /api/v1/live every ~20 s; when the version they saw changes, they
quietly reload their own data (which is still role-scoped as usual). The
version is just a timestamp, so it reveals nothing about what changed."""
from __future__ import annotations

import logging
import time

from app.core.redis_client import _get, _set

logger = logging.getLogger("hdmc.live")

KEY = "live:version"
TTL_SECONDS = 60 * 60 * 24 * 30

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Writes that change nothing another screen shows.
_SKIP_PREFIXES = (
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
    "/api/v1/auth/logout",
    "/api/v1/auth/google",
    "/api/v1/auth/resend-code",
    "/api/v1/auth/forgot-password",
    "/api/v1/notifications",
)


def is_data_change(method: str, path: str, status: int) -> bool:
    return (
        method in WRITE_METHODS
        and status < 400
        and path.startswith("/api/v1/")
        and not path.startswith(_SKIP_PREFIXES)
        and "/export" not in path
    )


def bump_version() -> None:
    try:
        _set(KEY, str(time.time_ns()), TTL_SECONDS)
    except Exception:  # never fail a request because live updates hiccupped
        logger.warning("could not bump live version", exc_info=True)


def get_version() -> str:
    try:
        return _get(KEY) or "0"
    except Exception:
        logger.warning("could not read live version", exc_info=True)
        return "0"
