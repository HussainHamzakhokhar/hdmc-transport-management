"""Contract repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.core.scoping import get_contractor_id_for_user
from app.models.contract import Contract, ContractStatus
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, requesting_user)
        if cid is None:
            return q.filter(Contract.id == uuid.UUID(int=0))
        return q.filter(Contract.contractor_id == cid)
    return q.filter(Contract.id == uuid.UUID(int=0))


def list_contracts(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    status: Optional[ContractStatus] = None,
) -> tuple[List[Contract], int]:
    q = active_only(db.query(Contract), Contract).options(
        joinedload(Contract.contractor),
        joinedload(Contract.material),
    )
    q = _scope(db, q, requesting_user=requesting_user)
    if status:
        q = q.filter(Contract.status == status)
    if search:
        from sqlalchemy import or_
        q = q.filter(or_(
            Contract.project_name.ilike(f"%{search}%"),
            Contract.contract_number.ilike(f"%{search}%"),
        ))
    q = q.order_by(Contract.created_at.desc())
    return paginate_query(q, page, page_size)


def get_contract_by_id(
    db: Session,
    contract_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Contract]:
    q = active_only(db.query(Contract), Contract).options(
        joinedload(Contract.contractor),
        joinedload(Contract.trips),
    )
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(Contract.id == contract_id).first()


def create_contract(db: Session, data: dict) -> Contract:
    contract = Contract(**data)
    db.add(contract)
    db.flush()
    return contract


def update_contract(db: Session, contract: Contract, data: dict) -> Contract:
    for field, value in data.items():
        setattr(contract, field, value)
    db.flush()
    return contract


def soft_delete_contract(db: Session, contract: Contract) -> None:
    soft_delete_entity(contract, inactive_value=ContractStatus.CANCELLED)
