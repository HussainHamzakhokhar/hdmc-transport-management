"""Document / file upload record — linked to trips."""
import uuid
import enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Enum as SAEnum, ForeignKey, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip
    from .user import User


class DocumentType(str, enum.Enum):
    BUILTY = "BUILTY"
    WEIGHBRIDGE = "WEIGHBRIDGE"
    ROYALTY_RECEIPT = "ROYALTY_RECEIPT"
    FUEL_RECEIPT = "FUEL_RECEIPT"
    REACHING_RECEIPT = "REACHING_RECEIPT"
    PAYMENT_RECEIPT = "PAYMENT_RECEIPT"
    MATERIAL_RECEIPT = "MATERIAL_RECEIPT"
    OTHER = "OTHER"


class Document(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "documents"

    trip_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="SET NULL"), nullable=True
    )
    document_type: Mapped[DocumentType] = mapped_column(
        SAEnum(DocumentType), default=DocumentType.OTHER, nullable=False
    )

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # pdf, jpg, jpeg, png
    file_size_bytes: Mapped[Optional[int]] = mapped_column(nullable=True)

    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    trip: Mapped[Optional["Trip"]] = relationship("Trip", back_populates="documents")
    uploader: Mapped[Optional["User"]] = relationship("User", foreign_keys=[uploaded_by])

    def __repr__(self) -> str:
        return f"<Document {self.original_filename} [{self.document_type}]>"
