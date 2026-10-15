"""Contractor repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.core.scoping import get_contractor_id_for_user
from app.models.contractor import Contractor, ContractorStatus
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, requesting_user)
        if cid is None:
            return q.filter(Contractor.id == uuid.UUID(int=0))
        return q.filter(Contractor.id == cid)
    return q.filter(Contractor.id == uuid.UUID(int=0))


def list_contractors(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> tuple[List[Contractor], int]:
    q = active_only(db.query(Contractor), Contractor)
    q = _scope(db, q, requesting_user=requesting_user)
    if search:
        from sqlalchemy import or_
        q = q.filter(or_(
            Contractor.name.ilike(f"%{search}%"),
            Contractor.company_name.ilike(f"%{search}%"),
        ))
    q = q.order_by(Contractor.name)
    return paginate_query(q, page, page_size)


def get_contractor_by_id(
    db: Session,
    contractor_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Contractor]:
    q = active_only(db.query(Contractor), Contractor)
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(Contractor.id == contractor_id).first()


def create_contractor(db: Session, data: dict) -> Contractor:
    contractor = Contractor(**data)
    db.add(contractor)
    db.flush()
    return contractor


def update_contractor(db: Session, contractor: Contractor, data: dict) -> Contractor:
    for field, value in data.items():
        setattr(contractor, field, value)
    db.flush()
    return contractor


def soft_delete_contractor(db: Session, contractor: Contractor) -> None:
    soft_delete_entity(contractor, inactive_value=ContractorStatus.INACTIVE)
