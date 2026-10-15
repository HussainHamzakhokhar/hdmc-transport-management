"""Trip repository — all queries are role-scoped."""
from __future__ import annotations

import uuid
from datetime import date
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.core.scoping import apply_trip_scope, trip_visible
from app.models.trip import Trip, TripStatus
from app.models.user import User
from app.repositories.base_repo import active_only, soft_delete_entity


def list_trips(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    trip_status: Optional[TripStatus] = None,
    contractor_id: Optional[uuid.UUID] = None,
    adda_id: Optional[uuid.UUID] = None,
    contract_id: Optional[uuid.UUID] = None,
    offer_id: Optional[uuid.UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    search: Optional[str] = None,
) -> tuple[List[Trip], int]:
    q = active_only(db.query(Trip), Trip).options(
        joinedload(Trip.contractor),
        joinedload(Trip.adda),
        joinedload(Trip.dumper),
        joinedload(Trip.dumper_owner),
        joinedload(Trip.driver),
        joinedload(Trip.material),
        joinedload(Trip.supplier),
        joinedload(Trip.offer),
        joinedload(Trip.fuel_station),
    )
    q = apply_trip_scope(q, db, requesting_user=requesting_user)

    if trip_status:
        q = q.filter(Trip.trip_status == trip_status)
    if contractor_id:
        q = q.filter(Trip.contractor_id == contractor_id)
    if adda_id:
        q = q.filter(Trip.adda_id == adda_id)
    if contract_id:
        q = q.filter(Trip.contract_id == contract_id)
    if offer_id:
        q = q.filter(Trip.offer_id == offer_id)
    if date_from:
        q = q.filter(Trip.trip_date >= date_from)
    if date_to:
        q = q.filter(Trip.trip_date <= date_to)
    if search:
        from sqlalchemy import or_
        q = q.filter(or_(
            Trip.trip_number.ilike(f"%{search}%"),
            Trip.builty_number.ilike(f"%{search}%"),
            Trip.dispatch_code.ilike(f"%{search}%"),
        ))

    q = q.order_by(Trip.trip_date.desc(), Trip.created_at.desc())
    return paginate_query(q, page, page_size)


def get_trip_by_id(
    db: Session,
    trip_id: uuid.UUID,
    *,
    requesting_user: User,
) -> Optional[Trip]:
    trip = (
        active_only(db.query(Trip), Trip)
        .options(
            joinedload(Trip.contractor),
            joinedload(Trip.adda),
            joinedload(Trip.dumper_owner),
            joinedload(Trip.dumper),
            joinedload(Trip.driver),
            joinedload(Trip.material),
            joinedload(Trip.supplier),
            joinedload(Trip.measurements),
            joinedload(Trip.royalties),
            joinedload(Trip.fuel_records),
            joinedload(Trip.commissions),
            joinedload(Trip.reachings),
            joinedload(Trip.payments),
            joinedload(Trip.documents),
            joinedload(Trip.builty),
            joinedload(Trip.material_loadings),
            joinedload(Trip.offer),
            joinedload(Trip.fuel_station),
        )
        .filter(Trip.id == trip_id)
        .first()
    )
    if not trip_visible(db, trip, requesting_user=requesting_user):
        return None
    return trip


def soft_delete_trip(db: Session, trip: Trip) -> None:
    soft_delete_entity(trip, status_field="trip_status", inactive_value=TripStatus.CANCELLED)
