"""System-wide settings (branding, defaults) — DB-backed source of truth.
Redis caches these for fast reads; the DB row is what survives a cache flush."""
from typing import Any

from sqlalchemy import String, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDMixin, TimestampMixin


class SystemSetting(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value: Mapped[Any] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=False)

    def __repr__(self) -> str:
        return f"<SystemSetting {self.key}>"
