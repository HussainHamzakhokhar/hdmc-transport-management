"""Adda repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.core.scoping import get_adda_id_for_user, get_dumper_owner_id_for_user
from app.models.adda import Adda, AddaStatus
from app.models.dumper import Dumper
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, requesting_user)
        if aid is None:
            return q.filter(Adda.id == uuid.UUID(int=0))
        return q.filter(Adda.id == aid)
    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user) or uuid.UUID(int=0)
        return q.filter(Adda.id.in_(db.query(Dumper.adda_id).filter(Dumper.owner_id == oid)))
    return q.filter(Adda.id == uuid.UUID(int=0))


def list_addas(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> tuple[List[Adda], int]:
    q = active_only(db.query(Adda), Adda)
    q = _scope(db, q, requesting_user=requesting_user)
    if search:
        q = q.filter(Adda.name.ilike(f"%{search}%"))
    q = q.order_by(Adda.name)
    return paginate_query(q, page, page_size)


def get_adda_by_id(
    db: Session,
    adda_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Adda]:
    q = active_only(db.query(Adda), Adda)
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(Adda.id == adda_id).first()


def create_adda(db: Session, data: dict) -> Adda:
    adda = Adda(**data)
    db.add(adda)
    db.flush()
    return adda


def update_adda(db: Session, adda: Adda, data: dict) -> Adda:
    for field, value in data.items():
        setattr(adda, field, value)
    db.flush()
    return adda


def soft_delete_adda(db: Session, adda: Adda) -> None:
    soft_delete_entity(adda, inactive_value=AddaStatus.INACTIVE)
