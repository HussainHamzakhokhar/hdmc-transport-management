"""Adda Manager repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.core.scoping import get_adda_id_for_user
from app.models.adda import AddaManager
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, requesting_user)
        if aid is None:
            return q.filter(AddaManager.id == uuid.UUID(int=0))
        return q.filter(AddaManager.adda_id == aid)
    return q.filter(AddaManager.id == uuid.UUID(int=0))


def list_adda_managers(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    adda_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
) -> tuple[List[AddaManager], int]:
    q = active_only(db.query(AddaManager), AddaManager).options(joinedload(AddaManager.adda))
    q = _scope(db, q, requesting_user=requesting_user)
    if adda_id:
        q = q.filter(AddaManager.adda_id == adda_id)
    if search:
        q = q.filter(AddaManager.name.ilike(f"%{search}%"))
    q = q.order_by(AddaManager.name)
    return paginate_query(q, page, page_size)


def get_adda_manager_by_id(
    db: Session,
    manager_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[AddaManager]:
    q = active_only(db.query(AddaManager), AddaManager).options(joinedload(AddaManager.adda))
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(AddaManager.id == manager_id).first()


def create_adda_manager(db: Session, data: dict) -> AddaManager:
    manager = AddaManager(**data)
    db.add(manager)
    db.flush()
    return manager


def update_adda_manager(db: Session, manager: AddaManager, data: dict) -> AddaManager:
    for field, value in data.items():
        setattr(manager, field, value)
    db.flush()
    return manager


def soft_delete_adda_manager(db: Session, manager: AddaManager) -> None:
    soft_delete_entity(manager)
    manager.is_active = False
