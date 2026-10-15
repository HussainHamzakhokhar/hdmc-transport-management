"""Builty record — 1:1 with trip."""
import uuid
from datetime import date
from typing import Optional, TYPE_CHECKING

from sqlalchemy import String, Text, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip
    from .document import Document


class Builty(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "builtys"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    builty_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    trip: Mapped["Trip"] = relationship("Trip", back_populates="builty")
    document: Mapped[Optional["Document"]] = relationship("Document", foreign_keys=[document_id])

    def __repr__(self) -> str:
        return f"<Builty {self.builty_number}>"
