"""Material repository."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.models.material import Material
from app.models.user import User
from app.repositories.base_repo import active_only, soft_delete_entity


def list_materials(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
) -> tuple[List[Material], int]:
    q = active_only(db.query(Material), Material)
    if search:
        q = q.filter(Material.name.ilike(f"%{search}%"))
    q = q.order_by(Material.name)
    return paginate_query(q, page, page_size)


def get_material_by_id(
    db: Session,
    material_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Material]:
    return active_only(db.query(Material), Material).filter(Material.id == material_id).first()


def create_material(db: Session, data: dict) -> Material:
    material = Material(**data)
    db.add(material)
    db.flush()
    return material


def update_material(db: Session, material: Material, data: dict) -> Material:
    for field, value in data.items():
        setattr(material, field, value)
    db.flush()
    return material


def soft_delete_material(db: Session, material: Material) -> None:
    soft_delete_entity(material)
    material.is_active = False
