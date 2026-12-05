"""Trip business logic — numbering, transitions, recalculation."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models.trip import Trip, TripStatus, ReachingStatus, PaymentStatus, DUMPER_BUSY_STATUSES
from app.services.calculation_service import (
    commission_for_fare, fare_for_rate, net_dumper_payment, net_tons, net_weight_kg,
)
from app.utils.audit import log_action

STATUS_ORDER = list(TripStatus)


_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion


def generate_dispatch_code(db: Session) -> str:
    """Short code shown by the driver at the pump and the loading point —
    the same code reaches the transporter, pump and material source."""
    while True:
        code = "HD-" + "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
        if not db.query(Trip.id).filter(Trip.dispatch_code == code).first():
            return code


def recompute_fuel(trip: Trip) -> None:
    """Trip fuel deduction = sum of its fuel records marked deduct_from_fare.
    Always recomputed from the records, so an amount is never deducted twice."""
    trip.fuel_amount = sum(
        (Decimal(str(f.fuel_amount)) for f in trip.fuel_records
         if f.deleted_at is None and f.deduct_from_fare is not False),
        Decimal("0"),
    )
    recalculate_trip(trip)


def _record_deductions(trip: Trip) -> tuple[Decimal, Decimal]:
    """Royalty and material cost recovered from the transporter's fare — the
    records marked deduct_from_fare (a royalty the contractor pays directly
    is never deducted)."""
    from app.models.trip import RoyaltyPaidBy, RoyaltyStatus
    royalty = sum(
        (Decimal(str(r.amount or 0)) for r in trip.royalties
         if r.deleted_at is None and r.deduct_from_fare is not False and r.paid_by != RoyaltyPaidBy.CONTRACTOR
         and r.status != RoyaltyStatus.NOT_APPLICABLE),
        Decimal("0"),
    )
    material = sum(
        (Decimal(str(m.amount or 0)) for m in trip.material_loadings
         if m.deleted_at is None and m.deduct_from_fare is not False and m.payer != RoyaltyPaidBy.CONTRACTOR),
        Decimal("0"),
    )
    return royalty, material


def ensure_dumper_free(db: Session, dumper_id, *, exclude_trip_id=None) -> None:
    """A dumper can be on only one in-progress trip at a time."""
    if not dumper_id:
        return
    q = db.query(Trip.trip_number).filter(
        Trip.dumper_id == dumper_id,
        Trip.deleted_at.is_(None),
        Trip.trip_status.in_([TripStatus(s) for s in DUMPER_BUSY_STATUSES]),
    )
    if exclude_trip_id is not None:
        q = q.filter(Trip.id != exclude_trip_id)
    busy = q.first()
    if busy:
        raise api_error(409, "DUMPER_BUSY", f"This dumper is already on active trip {busy[0]}")


def generate_trip_number(db: Session) -> str:
    year = datetime.now().year
    prefix = f"TRP-{year}-"
    last = (
        db.query(Trip.trip_number)
        .filter(Trip.trip_number.like(f"{prefix}%"))
        .order_by(Trip.trip_number.desc())
        .first()
    )
    if last:
        try:
            seq = int(last[0].split("-")[-1]) + 1
        except ValueError:
            seq = db.query(func.count(Trip.id)).scalar() + 1
    else:
        seq = 1
    return f"{prefix}{seq:06d}"


def recalculate_trip(trip: Trip) -> None:
    """Single source of truth for trip-level derived fields — always routes
    through calculation_service so this can never drift from the unit-tested
    formulas, and always works in Decimal (PRD §6 / agent-instructions §4.6:
    money and weight are numeric, never float)."""
    if trip.gross_weight_kg is not None and trip.tare_weight_kg is not None:
        try:
            net_weight = net_weight_kg(Decimal(str(trip.gross_weight_kg)), Decimal(str(trip.tare_weight_kg)))
        except ValueError as exc:
            raise api_error(400, "INVALID_MEASUREMENT", str(exc))
        trip.net_weight_kg = net_weight
        trip.net_tons = net_tons(net_weight)

    # Offer-based PER_TON fares follow the measured weight.
    if trip.fare_rate is not None and trip.fare_rate_unit:
        fare = fare_for_rate(
            Decimal(str(trip.fare_rate)), trip.fare_rate_unit,
            Decimal(str(trip.net_tons)) if trip.net_tons is not None else None,
        )
        if fare is not None:
            trip.gross_fare = fare

    # The commission record must track the fare (a percentage is recomputed).
    if trip.gross_fare is not None and trip.commissions:
        c = trip.commissions[0]
        gross = Decimal(str(trip.gross_fare))
        if c.commission_type.value == "PERCENTAGE" and c.commission_rate is not None:
            c.commission_amount = commission_for_fare("PERCENTAGE", gross, rate=Decimal(str(c.commission_rate)))
        c.gross_fare = gross
        c.net_fare = gross - Decimal(str(c.commission_amount))
        trip.commission_amount = c.commission_amount

    royalty, material = _record_deductions(trip)
    trip.royalty_deducted = royalty
    trip.material_deducted = material

    if trip.gross_fare is not None:
        commission = Decimal(str(trip.commission_amount or 0))
        fuel = Decimal(str(trip.fuel_amount or 0))
        gross = Decimal(str(trip.gross_fare))
        trip.net_dumper_payment = net_dumper_payment(gross, commission, fuel, royalty, material)


def _label(status: TripStatus) -> str:
    return status.value.replace("_", " ").title()


def transition_trip(
    db: Session,
    trip: Trip,
    to_status: TripStatus,
    *,
    user_id: uuid.UUID,
    admin_override: bool = False,
) -> Trip:
    if to_status == trip.trip_status:
        raise api_error(400, "INVALID_TRANSITION", f"The trip is already {_label(to_status)}")

    if to_status == TripStatus.CANCELLED:
        if trip.trip_status in {TripStatus.PAID, TripStatus.COMPLETED}:
            raise api_error(400, "INVALID_TRANSITION", "Cannot cancel completed or paid trip")
        old = trip.trip_status
        trip.trip_status = TripStatus.CANCELLED
        log_action(db, user_id, "STATUS_CHANGE", "trip", str(trip.id), old, to_status.value)
        return trip

    if trip.trip_status == TripStatus.CANCELLED and not admin_override:
        raise api_error(400, "INVALID_TRANSITION", "Only Jeevay Rana Brothers can re-open a cancelled trip")

    current_idx = STATUS_ORDER.index(trip.trip_status)
    new_idx = STATUS_ORDER.index(to_status)

    # Jeevay Rana Brothers (admin override) may set the timeline to any step, forwards or
    # back; everyone else moves forward one step at a time.
    if not admin_override:
        if new_idx <= current_idx:
            raise api_error(400, "INVALID_TRANSITION", f"Cannot move from {_label(trip.trip_status)} back to {_label(to_status)}")
        if new_idx > current_idx + 1:
            raise api_error(400, "SKIP_NOT_ALLOWED", "Cannot skip more than one step without Jeevay Rana Brothers override")

    # Putting the dumper back on the road needs it to be free.
    if to_status.value in DUMPER_BUSY_STATUSES and trip.trip_status.value not in DUMPER_BUSY_STATUSES:
        ensure_dumper_free(db, trip.dumper_id, exclude_trip_id=trip.id)

    if to_status in {TripStatus.PAID, TripStatus.COMPLETED}:
        from app.models.measurement import VerificationStatus
        verified = any(m.verification_status == VerificationStatus.VERIFIED for m in trip.measurements)
        if not verified and not admin_override:
            raise api_error(400, "MEASUREMENT_REQUIRED", "Measurement must be verified before payment")
        if not any(p.deleted_at is None for p in trip.payments):
            raise api_error(400, "PAYMENT_REQUIRED",
                            "Record the payment first (Bills & Pay Orders → tick Paid), then set the trip to Paid")

    if to_status == TripStatus.COMPLETED:
        # Completion means the operational and financial steps are all done.
        if trip.reaching_status not in {ReachingStatus.REACHED, ReachingStatus.VERIFIED} and not admin_override:
            raise api_error(400, "REACHING_REQUIRED", "Record the reaching / delivery before completing the trip")
        if trip.payment_status != PaymentStatus.PAID:
            raise api_error(400, "PAYMENT_OUTSTANDING", "The dumper settlement must be fully paid before completion")

    old = trip.trip_status
    trip.trip_status = to_status
    log_action(db, user_id, "STATUS_CHANGE", "trip", str(trip.id), old.value, to_status.value)
    sync_contract_status(db, trip, user_id=user_id)
    return trip


_TRIP_STARTED = {
    TripStatus.BUILTY_ISSUED, TripStatus.LOADING, TripStatus.LOADED, TripStatus.ON_ROUTE,
    TripStatus.REACHED, TripStatus.MEASUREMENT_VERIFIED, TripStatus.PAYMENT_PENDING, TripStatus.PAID,
}


def sync_contract_status(db: Session, trip: Trip, *, user_id: Optional[uuid.UUID]) -> None:
    """Move an offer-workflow contract along as its trips progress:
    ASSIGNED -> IN_PROGRESS when a trip starts; -> COMPLETED when every
    required dumper's trip is completed. Legacy ACTIVE contracts are left alone."""
    from app.models.contract import Contract, ContractStatus

    if not trip.contract_id:
        return
    contract = db.query(Contract).filter(Contract.id == trip.contract_id).first()
    if not contract or contract.status not in {
        ContractStatus.PUBLISHED, ContractStatus.ASSIGNED, ContractStatus.IN_PROGRESS,
    }:
        return
    db.flush()
    trips = db.query(Trip).filter(Trip.contract_id == contract.id, Trip.deleted_at.is_(None)).all()
    live = [t for t in trips if t.trip_status != TripStatus.CANCELLED]
    new_status = contract.status
    required = contract.required_dumpers or 0
    if live and all(t.trip_status == TripStatus.COMPLETED for t in live) and len(live) >= required:
        new_status = ContractStatus.COMPLETED
    elif any(t.trip_status in _TRIP_STARTED or t.trip_status == TripStatus.COMPLETED for t in live):
        new_status = ContractStatus.IN_PROGRESS
    if new_status != contract.status:
        old = contract.status.value
        contract.status = new_status
        log_action(db, user_id, "STATUS_CHANGE", "contract", str(contract.id), old, new_status.value)
        from app.services.notification_service import notify, contractor_user_ids
        notify(
            db, contractor_user_ids(db, contract.contractor_id),
            f"Contract {contract.contract_number} is now {new_status.value.replace('_', ' ').title()}",
            link="/contracts", category="contract",
        )
