"""Brute-force protection that works on Vercel.

slowapi keeps its counters in each serverless instance's memory, so an
attacker spread over many instances barely notices it. These counters live in
the shared key-value store (Postgres `kv_store` on Vercel), so a lock applies
everywhere at once.

Two kinds of buckets:
- per account (email) — stops password guessing against one person, from any
  number of IPs;
- per IP — stops one machine spraying many accounts.
"""
from __future__ import annotations

import os
import time
from typing import Optional

from fastapi import HTTPException, Request

from app.core.redis_client import cache_delete, cache_get, cache_set

ON_VERCEL = bool(os.environ.get("VERCEL"))


def client_ip(request: Request) -> str:
    """The visitor's real IP. On Vercel the edge network sets x-real-ip /
    x-forwarded-for itself (a value sent by the visitor is overwritten), so
    they can be trusted there — and only there."""
    if ON_VERCEL:
        real = request.headers.get("x-real-ip")
        if real:
            return real.strip()
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _key(bucket: str, ident: str) -> str:
    return f"throttle:{bucket}:{ident.lower()[:200]}"


def _entry(bucket: str, ident: str) -> dict:
    try:
        e = cache_get(_key(bucket, ident))
    except Exception:  # store hiccup: fail open rather than lock everyone out
        return {"n": 0, "until": 0}
    return e if isinstance(e, dict) else {"n": 0, "until": 0}


def _minutes(seconds: float) -> int:
    return max(1, int(seconds // 60) + (1 if seconds % 60 else 0))


def check_blocked(bucket: str, ident: Optional[str], message: str) -> None:
    """Raise 429 if this account / IP is currently locked."""
    if not ident:
        return
    left = _entry(bucket, ident).get("until", 0) - time.time()
    if left > 0:
        raise HTTPException(status_code=429, detail=message.format(minutes=_minutes(left)))


def record_attempt(bucket: str, ident: Optional[str], limit: int, window_seconds: int, lock_seconds: int) -> None:
    """Count one failed (or rate-limited) attempt; lock after `limit` within the window."""
    if not ident:
        return
    now = time.time()
    e = _entry(bucket, ident)
    if e.get("start", 0) + window_seconds < now:
        e = {"n": 0, "start": now, "until": 0}
    e["n"] = e.get("n", 0) + 1
    if e["n"] >= limit:
        e["until"] = now + lock_seconds
    try:
        cache_set(_key(bucket, ident), e, ttl_seconds=max(window_seconds, lock_seconds) + 60)
    except Exception:
        pass


def clear(bucket: str, ident: Optional[str]) -> None:
    if not ident:
        return
    try:
        cache_delete(_key(bucket, ident))
    except Exception:
        pass


def hit(request: Request, bucket: str, limit: int, window_seconds: int, message: str,
        ident: Optional[str] = None) -> None:
    """Plain rate limit for actions that are costly whether or not they
    succeed (sending emails, creating sign-ups): at most `limit` per window
    per IP (or per `ident`)."""
    who = ident or client_ip(request)
    check_blocked(bucket, who, message)
    record_attempt(bucket, who, limit + 1, window_seconds, window_seconds)
    # record_attempt locks on the (limit+1)th call, so the limit-th call passes.
    check_blocked(bucket, who, message)


# Login policy
LOGIN_ACCOUNT_LIMIT = 8        # wrong passwords for one account …
LOGIN_IP_LIMIT = 30            # … or from one IP …
LOGIN_WINDOW = 15 * 60         # … within 15 minutes …
LOGIN_LOCK = 15 * 60           # … locks it for 15 minutes.
LOCKED_MESSAGE = "Too many wrong attempts. For your safety sign-in is locked for {minutes} min — try again later or reset your password."
