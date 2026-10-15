"""Dumper repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.core.scoping import get_adda_id_for_user, get_driver_id_for_user, get_dumper_owner_id_for_user
from app.models.dumper import Dumper, DumperStatus
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        if oid is None:
            return q.filter(Dumper.id == uuid.UUID(int=0))
        return q.filter(Dumper.owner_id == oid)
    if requesting_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, requesting_user)
        if aid is None:
            return q.filter(Dumper.id == uuid.UUID(int=0))
        return q.filter(Dumper.adda_id == aid)
    if requesting_user.role == UserRole.DRIVER:
        return q.filter(Dumper.driver_id == (get_driver_id_for_user(db, requesting_user) or uuid.UUID(int=0)))
    return q.filter(Dumper.id == uuid.UUID(int=0))


def list_dumpers(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    owner_id: Optional[uuid.UUID] = None,
    adda_id: Optional[uuid.UUID] = None,
) -> tuple[List[Dumper], int]:
    q = active_only(db.query(Dumper), Dumper).options(joinedload(Dumper.owner))
    q = _scope(db, q, requesting_user=requesting_user)
    if search:
        q = q.filter(Dumper.vehicle_number.ilike(f"%{search}%"))
    if owner_id:
        q = q.filter(Dumper.owner_id == owner_id)
    if adda_id:
        q = q.filter(Dumper.adda_id == adda_id)
    q = q.order_by(Dumper.vehicle_number)
    return paginate_query(q, page, page_size)


def get_dumper_by_id(
    db: Session,
    dumper_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Dumper]:
    q = active_only(db.query(Dumper), Dumper).options(joinedload(Dumper.owner))
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(Dumper.id == dumper_id).first()


def create_dumper(db: Session, data: dict) -> Dumper:
    dumper = Dumper(**data)
    db.add(dumper)
    db.flush()
    return dumper


def update_dumper(db: Session, dumper: Dumper, data: dict) -> Dumper:
    for field, value in data.items():
        setattr(dumper, field, value)
    db.flush()
    return dumper


def soft_delete_dumper(db: Session, dumper: Dumper) -> None:
    soft_delete_entity(dumper, inactive_value=DumperStatus.INACTIVE)
    dumper.is_active = False
