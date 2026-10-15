"""Dumper Owner repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.core.scoping import get_dumper_owner_id_for_user
from app.models.dumper_owner import DumperOwner, DumperOwnerStatus
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        if oid is None:
            return q.filter(DumperOwner.id == uuid.UUID(int=0))
        return q.filter(DumperOwner.id == oid)
    if requesting_user.role == UserRole.ADDA_MANAGER:
        return q
    return q.filter(DumperOwner.id == uuid.UUID(int=0))


def list_dumper_owners(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> tuple[List[DumperOwner], int]:
    q = active_only(db.query(DumperOwner), DumperOwner)
    q = _scope(db, q, requesting_user=requesting_user)
    if search:
        from sqlalchemy import or_
        q = q.filter(or_(
            DumperOwner.name.ilike(f"%{search}%"),
            DumperOwner.phone.ilike(f"%{search}%"),
        ))
    q = q.order_by(DumperOwner.name)
    return paginate_query(q, page, page_size)


def get_dumper_owner_by_id(
    db: Session,
    owner_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[DumperOwner]:
    q = active_only(db.query(DumperOwner), DumperOwner)
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(DumperOwner.id == owner_id).first()


def create_dumper_owner(db: Session, data: dict) -> DumperOwner:
    owner = DumperOwner(**data)
    db.add(owner)
    db.flush()
    return owner


def update_dumper_owner(db: Session, owner: DumperOwner, data: dict) -> DumperOwner:
    for field, value in data.items():
        setattr(owner, field, value)
    db.flush()
    return owner


def soft_delete_dumper_owner(db: Session, owner: DumperOwner) -> None:
    soft_delete_entity(owner, inactive_value=DumperOwnerStatus.INACTIVE)
