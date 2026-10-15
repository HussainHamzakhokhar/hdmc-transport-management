"""Key-value entries with expiry — the Postgres stand-in for Redis on Vercel.
Holds refresh tokens, password-reset tokens, export jobs and short-lived
caches when no Redis is available (see app/core/redis_client.py)."""
from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class KVEntry(Base):
    __tablename__ = "kv_store"

    key: Mapped[str] = mapped_column(String(255), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<KVEntry {self.key}>"
