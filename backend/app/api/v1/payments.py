"""Payment endpoints with idempotency and nested trip routes."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, forbid_roles
from app.core.redis_client import cache_get, cache_set
from app.database import get_db
from app.core.pagination import PaginatedResponse
from app.models.payment import Payment, PartyType, PaymentStatus as PayRecStatus
from app.models.trip import PaymentStatus, Trip
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.repositories.payment_repo import get_payment_by_id, list_payments
from app.schemas.payment import PaymentCreate, PaymentRead, PaymentUpdate
from app.services.billing_service import complete_if_settled, update_trip_payment_status
from app.services.calculation_service import settlement_status
from app.utils.audit import log_action

router = APIRouter(tags=["Payments"])


def _update_trip_payment_status(trip: Trip) -> None:
    update_trip_payment_status(trip)


def _validate_amounts(gross, deductions, net, paid) -> None:
    for label, v in (("Gross", gross), ("Deductions", deductions), ("Net", net), ("Paid", paid)):
        if v is not None and Decimal(str(v)) < 0:
            raise HTTPException(status_code=400, detail=f"{label} amount cannot be negative")
    if Decimal(str(paid or 0)) > Decimal(str(net or 0)):
        raise HTTPException(status_code=400, detail="Paid amount cannot exceed the net amount")


def _derive_remaining(trip: Trip, payment: Payment) -> None:
    """Remaining = net due − everything paid to this party on the trip so far
    (several partial payments add up); status follows from it."""
    earlier = sum(
        (Decimal(str(p.paid_amount)) for p in trip.payments
         if p.id != payment.id and p.deleted_at is None and p.party_type == payment.party_type),
        Decimal("0"),
    )
    net = Decimal(str(payment.net_amount))
    paid_total = earlier + Decimal(str(payment.paid_amount))
    if paid_total > net:
        raise HTTPException(status_code=400, detail=f"Overpayment: only {net - earlier:,.2f} is outstanding")
    payment.remaining_amount = net - paid_total
    payment.status = PaymentStatus(settlement_status(net, paid_total))


@router.get("/trips/{trip_id}/payments", response_model=List[PaymentRead])
def list_trip_payments(
    trip_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    forbid_roles(current_user, UserRole.DRIVER, UserRole.FUEL_PROVIDER, UserRole.MATERIAL_PROVIDER)
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if current_user.role == UserRole.CONTRACTOR:
        return [p for p in trip.payments if p.party_type == PartyType.CONTRACTOR and p.deleted_at is None]
    return [p for p in trip.payments if p.deleted_at is None]


@router.post("/trips/{trip_id}/payments", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
def create_trip_payment(
    trip_id: uuid.UUID,
    payload: PaymentCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    idempotency_key: Annotated[Optional[str], Header(alias="Idempotency-Key")] = None,
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    if idempotency_key:
        cached = cache_get(f"idempotency:payment:{idempotency_key}")
        if cached:
            existing = db.query(Payment).filter(Payment.id == uuid.UUID(cached)).first()
            if existing:
                return existing

    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    _validate_amounts(payload.gross_amount, payload.deductions, payload.net_amount, payload.paid_amount)
    data = payload.model_dump(exclude={"trip_id", "status", "remaining_amount"})
    payment = Payment(**data, trip_id=trip.id, recorded_by=current_user.id)
    _derive_remaining(trip, payment)
    db.add(payment)
    db.flush()
    trip.payments.append(payment)
    _update_trip_payment_status(trip)
    complete_if_settled(db, trip, current_user.id)
    log_action(db, current_user.id, "CREATE", "payment", str(payment.id), None, float(payment.paid_amount))
    db.commit()
    db.refresh(payment)

    if idempotency_key:
        cache_set(f"idempotency:payment:{idempotency_key}", str(payment.id), ttl_seconds=86400)

    return payment


@router.get("/payments", response_model=PaginatedResponse[PaymentRead])
def list_payments_statement(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    party_type: Optional[PartyType] = Query(None),
    party_id: Optional[uuid.UUID] = Query(None),
    trip_id: Optional[uuid.UUID] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = list_payments(
        db,
        requesting_user=current_user,
        page=page,
        page_size=page_size,
        party_type=party_type,
        party_id=party_id,
        trip_id=trip_id,
    )
    return PaginatedResponse(
        items=[PaymentRead.model_validate(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/payments", response_model=PaymentRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_payment_legacy(
    payload: PaymentCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    return create_trip_payment(payload.trip_id, payload, current_user, db)


@router.patch("/payments/{payment_id}", response_model=PaymentRead)
def update_payment(
    payment_id: uuid.UUID,
    payload: PaymentUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    payment = get_payment_by_id(db, payment_id, requesting_user=current_user)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    old_paid = payment.paid_amount
    for field, value in payload.model_dump(exclude_unset=True, exclude={"status"}).items():
        setattr(payment, field, value)
    _validate_amounts(payment.gross_amount, payment.deductions, payment.net_amount, payment.paid_amount)
    trip = get_trip_by_id(db, payment.trip_id, requesting_user=current_user)
    if trip:
        _derive_remaining(trip, payment)
        _update_trip_payment_status(trip)
    log_action(db, current_user.id, "UPDATE", "payment", str(payment_id), old_paid, payment.paid_amount)
    db.commit()
    return payment
