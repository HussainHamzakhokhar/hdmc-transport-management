"""Key-value store for cache, refresh tokens, and idempotency.

Backed by Redis where one runs alongside the app (Docker Compose), and by the
`kv_store` table in the main database on Vercel or when REDIS_URL is empty.
Vercel has no Redis of its own, and depending on an external free-tier Redis
broke every login once that database was deleted for inactivity — so on
Vercel these values live in Postgres, which the app needs anyway."""
from __future__ import annotations

import json
import os
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import redis
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings

USE_DB_STORE = bool(os.environ.get("VERCEL")) or not settings.REDIS_URL

_client: Optional[redis.Redis] = None
_table_ready = False


def get_redis() -> redis.Redis:
    """A slow/unreachable Redis must never hang the whole request — Redis is a
    cache layer, not a dependency the app should block indefinitely on."""
    global _client
    if _client is None:
        _client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
    return _client


# ── Database-backed store ─────────────────────────────────────────────────────

def _db_session():
    """Own short-lived session per call, so a cache write never commits or
    rolls back the caller's request transaction."""
    global _table_ready
    from app.database import SessionLocal, engine
    from app.models.kv_entry import KVEntry

    if not _table_ready:
        # Create the table on first use so a deploy works before migration 005
        # has been run. A concurrent cold start may win the race — that's fine.
        try:
            KVEntry.__table__.create(bind=engine, checkfirst=True)
        except SQLAlchemyError:
            pass
        _table_ready = True
    return SessionLocal()


def _db_set(key: str, value: str, ttl_seconds: int) -> None:
    from app.models.kv_entry import KVEntry

    now = datetime.now(timezone.utc)
    values = {"key": key, "value": value, "expires_at": now + timedelta(seconds=ttl_seconds)}
    db = _db_session()
    try:
        dialect = db.get_bind().dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert
        else:
            insert = None

        if insert is not None:
            stmt = insert(KVEntry).values(**values)
            stmt = stmt.on_conflict_do_update(
                index_elements=["key"],
                set_={"value": stmt.excluded.value, "expires_at": stmt.excluded.expires_at},
            )
            db.execute(stmt)
        else:
            db.merge(KVEntry(**values))

        # Expired rows are skipped on read; sweep them out now and then.
        if random.random() < 0.02:
            db.execute(delete(KVEntry).where(KVEntry.expires_at < now))
        db.commit()
    finally:
        db.close()


def _db_get(key: str) -> Optional[str]:
    from app.models.kv_entry import KVEntry

    db = _db_session()
    try:
        row = db.execute(select(KVEntry).where(KVEntry.key == key)).scalar_one_or_none()
        if row is None:
            return None
        expires_at = row.expires_at
        if expires_at.tzinfo is None:  # SQLite drops the timezone
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            return None
        return row.value
    finally:
        db.close()


def _db_delete(key: str) -> None:
    from app.models.kv_entry import KVEntry

    db = _db_session()
    try:
        db.execute(delete(KVEntry).where(KVEntry.key == key))
        db.commit()
    finally:
        db.close()


# ── Backend-agnostic primitives ───────────────────────────────────────────────

def _set(key: str, value: str, ttl_seconds: int) -> None:
    if USE_DB_STORE:
        _db_set(key, value, ttl_seconds)
    else:
        get_redis().setex(key, ttl_seconds, value)


def _get(key: str) -> Optional[str]:
    if USE_DB_STORE:
        return _db_get(key)
    return get_redis().get(key)


def _delete(key: str) -> None:
    if USE_DB_STORE:
        _db_delete(key)
    else:
        get_redis().delete(key)


def cache_get(key: str) -> Optional[Any]:
    raw = _get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def cache_set(key: str, value: Any, ttl_seconds: int = 120) -> None:
    _set(key, json.dumps(value, default=str), ttl_seconds)


def cache_delete(key: str) -> None:
    _delete(key)


def refresh_store(token_id: str, user_id: str, ttl_seconds: int) -> None:
    _set(f"refresh:{token_id}", user_id, ttl_seconds)


def refresh_get(token_id: str) -> Optional[str]:
    return _get(f"refresh:{token_id}")


def refresh_revoke(token_id: str) -> None:
    _delete(f"refresh:{token_id}")
