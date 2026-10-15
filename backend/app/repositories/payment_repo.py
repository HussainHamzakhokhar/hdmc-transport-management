"""Payment repository — role-scoped statement queries."""
from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.core.scoping import (
    apply_trip_scope,
    get_contractor_id_for_user,
    get_dumper_owner_id_for_user,
    get_fuel_station_id_for_user,
    get_supplier_id_for_user,
)
from app.models.payment import Payment, PartyType
from app.models.trip import Trip
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only


def list_payments(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    party_type: Optional[PartyType] = None,
    party_id: Optional[uuid.UUID] = None,
    trip_id: Optional[uuid.UUID] = None,
) -> tuple[List[Payment], int]:
    q = active_only(db.query(Payment), Payment).options(joinedload(Payment.trip))

    if trip_id:
        q = q.filter(Payment.trip_id == trip_id)

    if requesting_user.role != UserRole.SUPER_ADMIN:
        scoped_trips = apply_trip_scope(db.query(Trip.id), db, requesting_user=requesting_user)
        q = q.filter(Payment.trip_id.in_(scoped_trips))

    if party_type:
        q = q.filter(Payment.party_type == party_type)
    if party_id:
        q = q.filter(Payment.party_id == party_id)

    if requesting_user.role == UserRole.DUMPER_OWNER and not party_id:
        oid = get_dumper_owner_id_for_user(db, requesting_user)
        if oid:
            q = q.filter(Payment.party_type == PartyType.DUMPER_OWNER, Payment.party_id == oid)

    if requesting_user.role == UserRole.CONTRACTOR and not party_id:
        cid = get_contractor_id_for_user(db, requesting_user)
        if cid:
            q = q.filter(Payment.party_type == PartyType.CONTRACTOR, Payment.party_id == cid)

    if requesting_user.role == UserRole.ADDA_MANAGER:
        q = q.filter(Payment.party_type.in_([PartyType.DUMPER_OWNER, PartyType.ADDA_MANAGER]))
    if requesting_user.role == UserRole.FUEL_PROVIDER:
        sid = get_fuel_station_id_for_user(db, requesting_user) or uuid.UUID(int=0)
        q = q.filter(Payment.party_type == PartyType.FUEL_PROVIDER, Payment.party_id == sid)
    if requesting_user.role == UserRole.MATERIAL_PROVIDER:
        sid = get_supplier_id_for_user(db, requesting_user) or uuid.UUID(int=0)
        q = q.filter(Payment.party_type == PartyType.MATERIAL_PROVIDER, Payment.party_id == sid)
    if requesting_user.role == UserRole.DRIVER:
        q = q.filter(Payment.id == uuid.UUID(int=0))

    q = q.order_by(Payment.payment_date.desc().nullslast(), Payment.created_at.desc())
    return paginate_query(q, page, page_size)


def get_payment_by_id(
    db: Session,
    payment_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Payment]:
    payment = active_only(db.query(Payment), Payment).filter(Payment.id == payment_id).first()
    if not payment:
        return None
    from app.repositories.trip_repo import get_trip_by_id
    trip = get_trip_by_id(db, payment.trip_id, requesting_user=requesting_user)
    return payment if trip else None
