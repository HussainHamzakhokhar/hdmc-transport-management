"""
User model — authentication and role-based access control.
"""
import uuid
import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Boolean, Enum as SAEnum, DateTime, event
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .contractor import Contractor
    from .adda import AddaManager
    from .dumper_owner import DumperOwner
    from .audit_log import AuditLog


class UserRole(str, enum.Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADDA_MANAGER = "ADDA_MANAGER"
    CONTRACTOR = "CONTRACTOR"
    DUMPER_OWNER = "DUMPER_OWNER"
    DRIVER = "DRIVER"
    MATERIAL_PROVIDER = "MATERIAL_PROVIDER"
    FUEL_PROVIDER = "FUEL_PROVIDER"


class ApprovalStatus(str, enum.Enum):
    """Access-request state. A signed-up (or Google-verified) person gets no
    access until an administrator approves them and confirms their role."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class User(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    # Normalised mailbox (gmail dots / +tags removed). Unique, and never freed —
    # deleted and rejected accounts keep theirs, so an email is used only once.
    email_key: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    # Set when the person typed the code we emailed (or signed up with Google).
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), nullable=False, default=UserRole.ADDA_MANAGER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # ── Access request / approval ────────────────────────────────────────────
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus), default=ApprovalStatus.APPROVED, nullable=False
    )
    requested_role: Mapped[Optional[UserRole]] = mapped_column(SAEnum(UserRole), nullable=True)
    organization_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    request_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Sessions (access + refresh tokens) issued before this moment are void —
    # set on password change / reset so a stolen login stops working.
    tokens_valid_after: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Google account subject ("sub") — identity only, never grants a role.
    google_sub: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)

    # Relationships (back-references)
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="user", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<User {self.email} [{self.role}]>"


@event.listens_for(User, "before_insert")
def _set_email_key(_mapper, _connection, target: User) -> None:
    from app.utils.validation import email_key
    if target.email:
        target.email_key = email_key(target.email)


@event.listens_for(User, "before_update")
def _update_email_key(_mapper, _connection, target: User) -> None:
    # Only when the email itself changes — an older duplicate account left
    # without a key by migration 007 must still be able to sign in.
    from sqlalchemy import inspect
    from app.utils.validation import email_key
    if target.email and inspect(target).attrs.email.history.has_changes():
        target.email_key = email_key(target.email)
