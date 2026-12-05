"""Transportation offers — Jeevay Rana Brothers publishes, Addas / Dumper Owners respond,
Jeevay Rana Brothers confirms allocations, recipients assign dumpers (creating trips).

Recipients see only what they need to decide: never the Contractor, the
contract number, HDMC's contractor price or the other recipients."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse, paginate_query
from app.core.scoping import get_adda_id_for_user, get_dumper_owner_id_for_user
from app.database import get_db
from app.models.commission import CommissionType
from app.models.contract import Contract
from app.models.offer import (
    OfferRateUnit, OfferRecipient, OfferRecipientType, OfferResponseStatus, OfferStatus, TransportOffer,
)
from app.models.trip import Trip, TripStatus
from app.models.user import User, UserRole
from app.repositories.base_repo import active_only
from app.schemas.common import Money
from app.services import offer_service
from app.utils.audit import log_action

router = APIRouter(tags=["Offers"])


class OfferCreate(BaseModel):
    rate: Money = Field(ge=0)
    rate_unit: OfferRateUnit = OfferRateUnit.PER_DUMPER
    required_dumpers: int = Field(ge=1)
    material_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None
    fuel_station_id: Optional[uuid.UUID] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    quantity: Optional[Money] = None
    quantity_unit: Optional[str] = None
    commission_type: Optional[CommissionType] = None
    commission_amount: Optional[Money] = None
    commission_rate: Optional[Money] = None  # fraction, 0.05 = 5%
    distance_km: Optional[Money] = None
    fuel_limit_liters: Optional[Money] = None
    expected_loading_date: Optional[date] = None
    expires_at: Optional[datetime] = None
    terms: Optional[str] = None
    adda_ids: list[uuid.UUID] = []
    dumper_owner_ids: list[uuid.UUID] = []


class RespondRequest(BaseModel):
    action: Literal["ACCEPT", "DECLINE"]
    dumpers_offered: Optional[int] = Field(default=None, ge=1)
    note: Optional[str] = None


class ConfirmRequest(BaseModel):
    dumpers: int = Field(ge=1)


class AddRecipientsRequest(BaseModel):
    adda_ids: list[uuid.UUID] = []
    dumper_owner_ids: list[uuid.UUID] = []


class Assignment(BaseModel):
    dumper_id: uuid.UUID
    driver_id: Optional[uuid.UUID] = None


class AssignRequest(BaseModel):
    assignments: list[Assignment]


def _load(db: Session, offer_id: uuid.UUID) -> Optional[TransportOffer]:
    return (
        db.query(TransportOffer)
        .options(
            joinedload(TransportOffer.contract).joinedload(Contract.contractor),
            joinedload(TransportOffer.material),
            joinedload(TransportOffer.supplier),
            joinedload(TransportOffer.fuel_station),
            joinedload(TransportOffer.recipients).joinedload(OfferRecipient.adda),
            joinedload(TransportOffer.recipients).joinedload(OfferRecipient.dumper_owner),
            joinedload(TransportOffer.recipients).joinedload(OfferRecipient.responder),
        )
        .filter(TransportOffer.id == offer_id)
        .first()
    )


def _trip_counts(db: Session, offer: TransportOffer) -> dict:
    rows = db.query(Trip.offer_recipient_id).filter(
        Trip.offer_id == offer.id, Trip.deleted_at.is_(None), Trip.trip_status != TripStatus.CANCELLED,
    ).all()
    counts: dict = {}
    for (rid,) in rows:
        counts[rid] = counts.get(rid, 0) + 1
    return counts


def _recipient_dict(r: OfferRecipient, counts: dict) -> dict:
    return {
        "id": str(r.id),
        "recipient_type": r.recipient_type.value,
        "adda_id": str(r.adda_id) if r.adda_id else None,
        "dumper_owner_id": str(r.dumper_owner_id) if r.dumper_owner_id else None,
        "name": r.recipient_name,
        "status": r.status.value,
        "dumpers_offered": r.dumpers_offered,
        "dumpers_confirmed": r.dumpers_confirmed,
        "assigned_trips": counts.get(r.id, 0),
        "response_note": r.response_note,
        "responded_at": r.responded_at.isoformat() if r.responded_at else None,
        "responded_by_name": r.responder.full_name if r.responder else None,
    }


def serialize(db: Session, offer: TransportOffer, user: User) -> dict:
    counts = _trip_counts(db, offer)
    confirmed = offer_service.confirmed_total(offer)
    base = {
        "id": str(offer.id),
        "offer_number": offer.offer_number,
        "material_name": offer.material.name if offer.material else None,
        "supplier_name": offer.supplier.name if offer.supplier else None,
        "fuel_station_name": offer.fuel_station.name if offer.fuel_station else None,
        "loading_point": offer.loading_point,
        "destination": offer.destination,
        "quantity": float(offer.quantity) if offer.quantity is not None else None,
        "quantity_unit": offer.quantity_unit,
        "required_dumpers": offer.required_dumpers,
        "confirmed_dumpers": confirmed,
        "remaining_dumpers": max(offer.required_dumpers - confirmed, 0),
        "rate": float(offer.rate),
        "rate_unit": offer.rate_unit.value,
        "commission_type": offer.commission_type.value if offer.commission_type else None,
        "commission_amount": float(offer.commission_amount) if offer.commission_amount is not None else None,
        "commission_rate": float(offer.commission_rate) if offer.commission_rate is not None else None,
        "distance_km": float(offer.distance_km) if offer.distance_km is not None else None,
        "fuel_limit_liters": float(offer.fuel_limit_liters) if offer.fuel_limit_liters is not None else None,
        "expected_loading_date": offer.expected_loading_date.isoformat() if offer.expected_loading_date else None,
        "expires_at": offer.expires_at.isoformat() if offer.expires_at else None,
        "is_expired": offer_service.is_expired(offer),
        "terms": offer.terms,
        "status": offer.status.value,
        "published_at": offer.published_at.isoformat() if offer.published_at else None,
        "assigned_trips": sum(counts.values()),
    }
    if user.role == UserRole.SUPER_ADMIN:
        c = offer.contract
        base.update({
            "contract_id": str(c.id),
            "contract_number": c.contract_number,
            "project_name": c.project_name,
            "contractor_name": c.contractor.name if c.contractor else None,
            "contract_fare_per_trip": float(c.fare_per_trip) if c.fare_per_trip is not None else None,
            "recipients": [_recipient_dict(r, counts) for r in offer.recipients],
        })
    else:
        mine = offer_service.recipient_for_user(db, offer, user)
        base["my_response"] = _recipient_dict(mine, counts) if mine else None
        base["assigned_trips"] = counts.get(mine.id, 0) if mine else 0
    return base


def _visible_or_404(db: Session, offer_id: uuid.UUID, user: User) -> TransportOffer:
    offer = _load(db, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    if user.role == UserRole.SUPER_ADMIN:
        return offer
    if user.role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER} and offer_service.recipient_for_user(db, offer, user):
        return offer
    raise HTTPException(status_code=404, detail="Offer not found")


@router.get("/offers", response_model=PaginatedResponse[dict])
def list_offers(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[OfferStatus] = Query(None, alias="status"),
    contract_id: Optional[uuid.UUID] = None,
    response: Optional[OfferResponseStatus] = None,
):
    q = db.query(TransportOffer)
    if current_user.role == UserRole.SUPER_ADMIN:
        if contract_id:
            q = q.filter(TransportOffer.contract_id == contract_id)
    elif current_user.role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        if current_user.role == UserRole.ADDA_MANAGER:
            cond = OfferRecipient.adda_id == (get_adda_id_for_user(db, current_user) or uuid.UUID(int=0))
        else:
            cond = OfferRecipient.dumper_owner_id == (get_dumper_owner_id_for_user(db, current_user) or uuid.UUID(int=0))
        sub = db.query(OfferRecipient.offer_id).filter(cond)
        if response:
            sub = sub.filter(OfferRecipient.status == response)
        q = q.filter(TransportOffer.id.in_(sub))
    else:
        raise HTTPException(status_code=404, detail="Not found")
    if status_filter:
        q = q.filter(TransportOffer.status == status_filter)
    ids, total = paginate_query(q.with_entities(TransportOffer.id).order_by(TransportOffer.created_at.desc()), page, page_size)
    items = [serialize(db, _load(db, i[0]), current_user) for i in ids]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/offers/{offer_id}")
def get_offer(offer_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    return serialize(db, _visible_or_404(db, offer_id, current_user), current_user)


@router.post("/contracts/{contract_id}/offers", status_code=status.HTTP_201_CREATED)
def publish_offer(
    contract_id: uuid.UUID, payload: OfferCreate, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)],
):
    contract = active_only(db.query(Contract), Contract).filter(Contract.id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    data = payload.model_dump(exclude={"adda_ids", "dumper_owner_ids"})
    offer = offer_service.create_offer(
        db, contract, data, adda_ids=payload.adda_ids, dumper_owner_ids=payload.dumper_owner_ids, admin=admin,
    )
    db.commit()
    return serialize(db, _load(db, offer.id), admin)


@router.post("/offers/{offer_id}/recipients")
def add_recipients(
    offer_id: uuid.UUID, payload: AddRecipientsRequest, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)],
):
    offer = _load(db, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    if offer.status not in offer_service.LIVE_OFFER_STATUSES:
        raise HTTPException(status_code=400, detail="Recipients can only be added to an open offer")
    existing_addas = {r.adda_id for r in offer.recipients}
    existing_owners = {r.dumper_owner_id for r in offer.recipients}
    added = []
    for aid in dict.fromkeys(payload.adda_ids):
        if aid not in existing_addas:
            added.append(OfferRecipient(recipient_type=OfferRecipientType.ADDA, adda_id=aid))
    for oid in dict.fromkeys(payload.dumper_owner_ids):
        if oid not in existing_owners:
            added.append(OfferRecipient(recipient_type=OfferRecipientType.DUMPER_OWNER, dumper_owner_id=oid))
    for r in added:
        offer.recipients.append(r)
    db.flush()
    for r in added:
        db.refresh(r)
        offer_service.notify(
            db, offer_service.recipient_user_ids(db, r),
            f"New offer {offer.offer_number}: {offer.required_dumpers} dumper(s)",
            f"{offer.loading_point or '—'} → {offer.destination or '—'}", link="/offers", category="offer",
        )
    log_action(db, admin.id, "ADD_RECIPIENTS", "transport_offer", str(offer.id), None, len(added))
    db.commit()
    return serialize(db, _load(db, offer_id), admin)


@router.post("/offers/{offer_id}/respond")
def respond_to_offer(
    offer_id: uuid.UUID, payload: RespondRequest, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        raise HTTPException(status_code=403, detail="Only Adda Managers and Dumper Owners respond to offers")
    _visible_or_404(db, offer_id, current_user)
    offer_service.respond(
        db, offer_id, current_user, accept=payload.action == "ACCEPT",
        dumpers_offered=payload.dumpers_offered, note=payload.note,
    )
    db.commit()
    return serialize(db, _load(db, offer_id), current_user)


@router.post("/offers/{offer_id}/recipients/{recipient_id}/confirm")
def confirm(
    offer_id: uuid.UUID, recipient_id: uuid.UUID, payload: ConfirmRequest, admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    offer_service.confirm_allocation(db, offer_id, recipient_id, payload.dumpers, admin)
    db.commit()
    return serialize(db, _load(db, offer_id), admin)


@router.post("/offers/{offer_id}/recipients/{recipient_id}/release")
def release(offer_id: uuid.UUID, recipient_id: uuid.UUID, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    offer_service.release_recipient(db, offer_id, recipient_id, admin)
    db.commit()
    return serialize(db, _load(db, offer_id), admin)


@router.post("/offers/{offer_id}/close")
def close(offer_id: uuid.UUID, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    offer_service.close_offer(db, offer_id, admin, cancel=False)
    db.commit()
    return serialize(db, _load(db, offer_id), admin)


@router.post("/offers/{offer_id}/cancel")
def cancel(offer_id: uuid.UUID, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    offer_service.close_offer(db, offer_id, admin, cancel=True)
    db.commit()
    return serialize(db, _load(db, offer_id), admin)


@router.post("/offers/{offer_id}/recipients/{recipient_id}/assign")
def assign(
    offer_id: uuid.UUID, recipient_id: uuid.UUID, payload: AssignRequest, current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    _visible_or_404(db, offer_id, current_user)
    trips = offer_service.assign_dumpers(
        db, offer_id, recipient_id, [a.model_dump() for a in payload.assignments], current_user,
    )
    db.commit()
    return {
        "offer": serialize(db, _load(db, offer_id), current_user),
        "trips": [
            {"id": str(t.id), "trip_number": t.trip_number, "dispatch_code": t.dispatch_code,
             "dumper_id": str(t.dumper_id), "driver_id": str(t.driver_id) if t.driver_id else None}
            for t in trips
        ],
    }


@router.get("/offers/{offer_id}/trips")
def offer_trips(offer_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    offer = _visible_or_404(db, offer_id, current_user)
    q = db.query(Trip).options(joinedload(Trip.dumper), joinedload(Trip.driver)).filter(
        Trip.offer_id == offer.id, Trip.deleted_at.is_(None),
    )
    if current_user.role != UserRole.SUPER_ADMIN:
        mine = offer_service.recipient_for_user(db, offer, current_user)
        q = q.filter(Trip.offer_recipient_id == mine.id)
    return [
        {
            "id": str(t.id), "trip_number": t.trip_number, "dispatch_code": t.dispatch_code,
            "vehicle_number": t.dumper.vehicle_number if t.dumper else None,
            "driver_name": t.driver.name if t.driver else None,
            "trip_status": t.trip_status.value, "offer_recipient_id": str(t.offer_recipient_id) if t.offer_recipient_id else None,
        }
        for t in q.order_by(Trip.created_at).all()
    ]
