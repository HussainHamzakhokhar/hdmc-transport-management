"""Rate limiting — architecture.md §3.2/§7: keyed by user + IP, at the app layer
since there's no reverse proxy in front of the API at MVP scale."""
from __future__ import annotations

from fastapi import Request
from slowapi import Limiter


def _rate_limit_key(request: Request) -> str:
    """Prefer the authenticated user (decoded from the Bearer token) over raw
    IP, so a shared office/NAT IP doesn't throttle every user behind it
    together. Falls back to IP for unauthenticated requests (login, etc.)."""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        from app.auth.jwt import decode_access_token

        token_data = decode_access_token(auth[7:])
        if token_data is not None:
            return f"user:{token_data.user_id}"
    client = request.client
    return f"ip:{client.host}" if client else "ip:unknown"


limiter = Limiter(key_func=_rate_limit_key, default_limits=["100/minute"])
