"""Role-based data isolation filters."""
from __future__ import annotations

import uuid
from typing import Optional, Tuple

from sqlalchemy.orm import Query, Session

from app.models.user import User, UserRole
from app.models.contractor import Contractor
from app.models.adda import AddaManager
from app.models.dumper_owner import DumperOwner
from app.models.trip import Trip
from app.models.driver import Driver
from app.models.fuel import FuelRecord
from app.models.fuel_station import FuelStation
from app.models.material_supplier import MaterialSupplier
from app.models.material_loading import MaterialLoading
from app.models.marketplace import MarketplaceRequest, MarketplaceRequestStatus

_NONE = uuid.UUID(int=0)


def get_contractor_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.CONTRACTOR:
        return None
    row = db.query(Contractor).filter(Contractor.user_id == user.id).first()
    return row.id if row else None


def get_adda_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.ADDA_MANAGER:
        return None
    row = db.query(AddaManager).filter(AddaManager.user_id == user.id, AddaManager.is_active == True).first()
    return row.adda_id if row else None


def get_dumper_owner_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.DUMPER_OWNER:
        return None
    row = db.query(DumperOwner).filter(DumperOwner.user_id == user.id).first()
    return row.id if row else None


def get_driver_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.DRIVER:
        return None
    row = db.query(Driver).filter(Driver.user_id == user.id, Driver.deleted_at.is_(None)).first()
    return row.id if row else None


def get_fuel_station_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.FUEL_PROVIDER:
        return None
    row = db.query(FuelStation).filter(FuelStation.user_id == user.id, FuelStation.deleted_at.is_(None)).first()
    return row.id if row else None


def get_supplier_id_for_user(db: Session, user: User) -> Optional[uuid.UUID]:
    if user.role != UserRole.MATERIAL_PROVIDER:
        return None
    row = db.query(MaterialSupplier).filter(
        MaterialSupplier.user_id == user.id, MaterialSupplier.deleted_at.is_(None)
    ).first()
    return row.id if row else None


def _trip_scope_condition(db: Session, user: User):
    """SQL condition restricting Trip rows to the caller's tenant, or None for
    SUPER_ADMIN. Unlinked accounts match nothing."""
    role = user.role
    if role == UserRole.SUPER_ADMIN:
        return None
    if role == UserRole.CONTRACTOR:
        return Trip.contractor_id == (get_contractor_id_for_user(db, user) or _NONE)
    if role == UserRole.DUMPER_OWNER:
        return Trip.dumper_owner_id == (get_dumper_owner_id_for_user(db, user) or _NONE)
    if role == UserRole.ADDA_MANAGER:
        return Trip.adda_id == (get_adda_id_for_user(db, user) or _NONE)
    if role == UserRole.DRIVER:
        return Trip.driver_id == (get_driver_id_for_user(db, user) or _NONE)
    if role == UserRole.FUEL_PROVIDER:
        sid = get_fuel_station_id_for_user(db, user) or _NONE
        fuelled = db.query(FuelRecord.trip_id).filter(
            FuelRecord.fuel_station_id == sid, FuelRecord.deleted_at.is_(None)
        )
        return (Trip.fuel_station_id == sid) | Trip.id.in_(fuelled)
    if role == UserRole.MATERIAL_PROVIDER:
        sid = get_supplier_id_for_user(db, user) or _NONE
        loaded = db.query(MaterialLoading.trip_id).filter(
            MaterialLoading.supplier_id == sid, MaterialLoading.deleted_at.is_(None)
        )
        return (Trip.supplier_id == sid) | Trip.id.in_(loaded)
    return Trip.id == _NONE


def apply_trip_scope(query: Query, db: Session, *, requesting_user: User) -> Query:
    """Mandatory trip list/detail scoping for non-admin roles."""
    cond = _trip_scope_condition(db, requesting_user)
    return query if cond is None else query.filter(cond)


def trip_visible(db: Session, trip: Optional[Trip], *, requesting_user: User) -> bool:
    if trip is None:
        return False
    cond = _trip_scope_condition(db, requesting_user)
    if cond is None:
        return True
    return db.query(Trip.id).filter(Trip.id == trip.id, cond).first() is not None


def apply_marketplace_scope(query: Query, db: Session, *, requesting_user: User) -> Query:
    """Marketplace request list/detail scoping.

    SUPER_ADMIN sees everything. Contractor sees only their own requests.
    Adda Manager / Dumper Owner see requests open for locking (ADMIN_APPROVED,
    unclaimed) plus whichever ones they personally locked.
    """
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return query

    if requesting_user.role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, requesting_user)
        if cid is None:
            return query.filter(MarketplaceRequest.id == uuid.UUID(int=0))
        return query.filter(MarketplaceRequest.contractor_id == cid)

    if requesting_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, requesting_user)
        if aid is None:
            return query.filter(MarketplaceRequest.id == uuid.UUID(int=0))
        return query.filter(
            (MarketplaceRequest.status == MarketplaceRequestStatus.ADMIN_APPROVED)
            | (MarketplaceRequest.locked_by_adda_id == aid)
        )

    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        if oid is None:
            return query.filter(MarketplaceRequest.id == uuid.UUID(int=0))
        return query.filter(
            (MarketplaceRequest.status == MarketplaceRequestStatus.ADMIN_APPROVED)
            | (MarketplaceRequest.locked_by_dumper_owner_id == oid)
        )

    return query.filter(MarketplaceRequest.id == uuid.UUID(int=0))


def marketplace_request_visible(db: Session, req: Optional[MarketplaceRequest], *, requesting_user: User) -> bool:
    if req is None:
        return False
    if requesting_user.role == UserRole.SUPER_ADMIN:
        return True
    if requesting_user.role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, requesting_user)
        return cid is not None and req.contractor_id == cid
    if requesting_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, requesting_user)
        return aid is not None and (
            req.status == MarketplaceRequestStatus.ADMIN_APPROVED or req.locked_by_adda_id == aid
        )
    if requesting_user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        return oid is not None and (
            req.status == MarketplaceRequestStatus.ADMIN_APPROVED or req.locked_by_dumper_owner_id == oid
        )
    return False
