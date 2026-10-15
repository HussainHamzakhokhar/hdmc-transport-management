"""Driver repository — role-scoped queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.pagination import paginate_query
from app.core.scoping import get_adda_id_for_user, get_driver_id_for_user, get_dumper_owner_id_for_user
from app.models.driver import Driver, DriverStatus
from app.models.dumper import Dumper
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only, soft_delete_entity


def _scope(db: Session, q, *, requesting_user: User):
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return q
    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        if oid is None:
            return q.filter(Driver.id == uuid.UUID(int=0))
        return q.filter(Driver.owner_id == oid)
    if requesting_user.role == UserRole.ADDA_MANAGER:
        # Adda -> Dumpers -> Drivers: drivers employed by owners whose dumpers
        # stand at this adda, plus any driver assigned to one of its dumpers.
        aid = get_adda_id_for_user(db, requesting_user) or uuid.UUID(int=0)
        owners = db.query(Dumper.owner_id).filter(Dumper.adda_id == aid, Dumper.deleted_at.is_(None))
        assigned = db.query(Dumper.driver_id).filter(Dumper.adda_id == aid, Dumper.driver_id.isnot(None))
        return q.filter(Driver.owner_id.in_(owners) | Driver.id.in_(assigned))
    if requesting_user.role == UserRole.DRIVER:
        return q.filter(Driver.id == (get_driver_id_for_user(db, requesting_user) or uuid.UUID(int=0)))
    return q.filter(Driver.id == uuid.UUID(int=0))


def list_drivers(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    owner_id: Optional[uuid.UUID] = None,
) -> tuple[List[Driver], int]:
    q = active_only(db.query(Driver), Driver)
    q = _scope(db, q, requesting_user=requesting_user)
    if owner_id:
        q = q.filter(Driver.owner_id == owner_id)
    if search:
        q = q.filter(Driver.name.ilike(f"%{search}%"))
    q = q.order_by(Driver.name)
    return paginate_query(q, page, page_size)


def get_driver_by_id(
    db: Session,
    driver_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Driver]:
    q = active_only(db.query(Driver), Driver)
    q = _scope(db, q, requesting_user=requesting_user)
    return q.filter(Driver.id == driver_id).first()


def create_driver(db: Session, data: dict) -> Driver:
    driver = Driver(**data)
    db.add(driver)
    db.flush()
    return driver


def update_driver(db: Session, driver: Driver, data: dict) -> Driver:
    for field, value in data.items():
        setattr(driver, field, value)
    db.flush()
    return driver


def soft_delete_driver(db: Session, driver: Driver) -> None:
    soft_delete_entity(driver, inactive_value=DriverStatus.INACTIVE)
    driver.is_active = False
