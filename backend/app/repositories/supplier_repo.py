"""Material Supplier repository."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.models.material_supplier import MaterialSupplier, SupplierStatus
from app.models.user import User
from app.repositories.base_repo import active_only, soft_delete_entity


def list_suppliers(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> tuple[List[MaterialSupplier], int]:
    q = active_only(db.query(MaterialSupplier), MaterialSupplier)
    if search:
        q = q.filter(MaterialSupplier.name.ilike(f"%{search}%"))
    q = q.order_by(MaterialSupplier.name)
    return paginate_query(q, page, page_size)


def get_supplier_by_id(
    db: Session,
    supplier_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[MaterialSupplier]:
    return (
        active_only(db.query(MaterialSupplier), MaterialSupplier)
        .filter(MaterialSupplier.id == supplier_id)
        .first()
    )


def create_supplier(db: Session, data: dict) -> MaterialSupplier:
    supplier = MaterialSupplier(**data)
    db.add(supplier)
    db.flush()
    return supplier


def update_supplier(db: Session, supplier: MaterialSupplier, data: dict) -> MaterialSupplier:
    for field, value in data.items():
        setattr(supplier, field, value)
    db.flush()
    return supplier


def soft_delete_supplier(db: Session, supplier: MaterialSupplier) -> None:
    soft_delete_entity(supplier, inactive_value=SupplierStatus.INACTIVE)
