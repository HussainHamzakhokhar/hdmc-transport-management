"""Create in-app notifications for the people behind Jeevay Rana Brothers entities."""
from __future__ import annotations

import uuid
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.models.adda import AddaManager
from app.models.driver import Driver
from app.models.dumper_owner import DumperOwner
from app.models.fuel_station import FuelStation
from app.models.material_supplier import MaterialSupplier
from app.models.contractor import Contractor
from app.models.notification import Notification
from app.models.user import User, UserRole


def notify(
    db: Session,
    user_ids: Iterable[Optional[uuid.UUID]],
    title: str,
    body: Optional[str] = None,
    *,
    link: Optional[str] = None,
    category: Optional[str] = None,
) -> None:
    for uid in {u for u in user_ids if u}:
        db.add(Notification(user_id=uid, title=title, body=body, link=link, category=category))


def admin_user_ids(db: Session) -> list[uuid.UUID]:
    rows = db.query(User.id).filter(
        User.role == UserRole.SUPER_ADMIN, User.is_active == True, User.deleted_at.is_(None)  # noqa: E712
    ).all()
    return [r[0] for r in rows]


def adda_user_ids(db: Session, adda_id: Optional[uuid.UUID]) -> list[uuid.UUID]:
    if not adda_id:
        return []
    rows = db.query(AddaManager.user_id).filter(
        AddaManager.adda_id == adda_id, AddaManager.is_active == True, AddaManager.user_id.isnot(None)  # noqa: E712
    ).all()
    return [r[0] for r in rows]


def _single_user(db: Session, model, entity_id: Optional[uuid.UUID]) -> list[uuid.UUID]:
    if not entity_id:
        return []
    row = db.query(model.user_id).filter(model.id == entity_id).first()
    return [row[0]] if row and row[0] else []


def owner_user_ids(db: Session, owner_id) -> list[uuid.UUID]:
    return _single_user(db, DumperOwner, owner_id)


def contractor_user_ids(db: Session, contractor_id) -> list[uuid.UUID]:
    return _single_user(db, Contractor, contractor_id)


def driver_user_ids(db: Session, driver_id) -> list[uuid.UUID]:
    return _single_user(db, Driver, driver_id)


def fuel_station_user_ids(db: Session, station_id) -> list[uuid.UUID]:
    return _single_user(db, FuelStation, station_id)


def supplier_user_ids(db: Session, supplier_id) -> list[uuid.UUID]:
    return _single_user(db, MaterialSupplier, supplier_id)
