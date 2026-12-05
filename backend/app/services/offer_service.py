"""Transportation offer workflow.

Contract (private) -> Jeevay Rana Brothers publishes TransportOffer to selected Addas / Dumper
Owners -> each recipient accepts (saying how many dumpers it can supply) or
declines -> Jeevay Rana Brothers confirms an allocation per recipient (partial allocation
across several recipients is normal) -> the recipient assigns specific
dumpers/drivers, which creates trips in the existing Trip workflow, each with
a dispatch code for the pump and the loading point.

Invariants enforced here (and backed by DB constraints):
- confirmed dumpers across an offer's recipients never exceed required_dumpers
- trips created for a recipient never exceed its confirmed dumpers
- a dumper is never on two in-progress trips
"""
from __future__ import annotations

import random
import string
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.scoping import get_adda_id_for_user, get_dumper_owner_id_for_user
from app.models.adda import Adda, AddaManager
from app.models.commission import Commission, CommissionType
from app.models.contract import Contract, ContractStatus
from app.models.driver import Driver, DriverStatus
from app.models.dumper import Dumper, DumperStatus
from app.models.dumper_owner import DumperOwner
from app.models.offer import (
    OfferRateUnit, OfferRecipient, OfferRecipientType, OfferResponseStatus,
    OfferStatus, TransportOffer,
)
from app.models.trip import Trip, TripStatus, RoyaltyStatus
from app.models.user import User, UserRole
from app.services.calculation_service import commission_for_fare
from app.services.notification_service import (
    adda_user_ids, admin_user_ids, driver_user_ids, fuel_station_user_ids,
    notify, owner_user_ids, supplier_user_ids, contractor_user_ids,
)
from app.services.trip_service import (
    ensure_dumper_free, generate_dispatch_code, generate_trip_number, recalculate_trip,
)
from app.utils.audit import log_action

OFFERABLE_CONTRACT_STATUSES = {
    ContractStatus.APPROVED, ContractStatus.PUBLISHED,
    ContractStatus.ASSIGNED, ContractStatus.IN_PROGRESS, ContractStatus.ACTIVE,
}
LIVE_OFFER_STATUSES = {OfferStatus.OPEN, OfferStatus.PARTIALLY_ALLOCATED}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def generate_offer_number(db: Session) -> str:
    while True:
        number = "HDMC-O-" + "".join(random.choices(string.digits, k=5))
        if not db.query(TransportOffer.id).filter(TransportOffer.offer_number == number).first():
            return number


def is_expired(offer: TransportOffer) -> bool:
    if not offer.expires_at:
        return False
    expires = offer.expires_at
    if expires.tzinfo is None:  # SQLite drops tz
        expires = expires.replace(tzinfo=timezone.utc)
    return expires <= _now()


def confirmed_total(offer: TransportOffer, *, excluding: Optional[uuid.UUID] = None) -> int:
    return sum(
        r.dumpers_confirmed for r in offer.recipients
        if r.status == OfferResponseStatus.CONFIRMED and r.id != excluding
    )


def assigned_trip_count(db: Session, recipient_id: uuid.UUID) -> int:
    return db.query(Trip).filter(
        Trip.offer_recipient_id == recipient_id,
        Trip.deleted_at.is_(None),
        Trip.trip_status != TripStatus.CANCELLED,
    ).count()


def contract_unallocated(db: Session, contract: Contract, *, excluding_offer: Optional[uuid.UUID] = None) -> Optional[int]:
    """Dumpers of the contract not yet covered by a live offer or a confirmed
    allocation. None when the contract has no required_dumpers figure."""
    if not contract.required_dumpers:
        return None
    committed = 0
    for offer in db.query(TransportOffer).filter(TransportOffer.contract_id == contract.id).all():
        if offer.id == excluding_offer or offer.status == OfferStatus.CANCELLED:
            continue
        if offer.status in LIVE_OFFER_STATUSES | {OfferStatus.FULLY_ALLOCATED}:
            committed += offer.required_dumpers
        else:  # CLOSED: only what was actually confirmed counts
            committed += confirmed_total(offer)
    return max(contract.required_dumpers - committed, 0)


def refresh_offer_status(offer: TransportOffer) -> None:
    if offer.status in {OfferStatus.CLOSED, OfferStatus.CANCELLED}:
        return
    total = confirmed_total(offer)
    if total >= offer.required_dumpers:
        offer.status = OfferStatus.FULLY_ALLOCATED
    elif total > 0:
        offer.status = OfferStatus.PARTIALLY_ALLOCATED
    else:
        offer.status = OfferStatus.OPEN


def recipient_user_ids(db: Session, r: OfferRecipient) -> list[uuid.UUID]:
    if r.recipient_type == OfferRecipientType.ADDA:
        return adda_user_ids(db, r.adda_id)
    return owner_user_ids(db, r.dumper_owner_id)


def recipient_for_user(db: Session, offer: TransportOffer, user: User) -> Optional[OfferRecipient]:
    if user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, user)
        return next((r for r in offer.recipients if aid and r.adda_id == aid), None)
    if user.role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, user)
        return next((r for r in offer.recipients if oid and r.dumper_owner_id == oid), None)
    return None


def _lock_offer(db: Session, offer_id: uuid.UUID) -> TransportOffer:
    offer = (
        db.query(TransportOffer)
        .filter(TransportOffer.id == offer_id)
        .with_for_update()
        .first()
    )
    if not offer:
        raise api_error(404, "NOT_FOUND", "Offer not found")
    return offer


# ── Publish ──────────────────────────────────────────────────────────────────

def create_offer(
    db: Session,
    contract: Contract,
    data: dict,
    *,
    adda_ids: Iterable[uuid.UUID],
    dumper_owner_ids: Iterable[uuid.UUID],
    admin: User,
) -> TransportOffer:
    if contract.status not in OFFERABLE_CONTRACT_STATUSES:
        raise api_error(400, "CONTRACT_NOT_APPROVED",
                        f"Approve the contract before publishing an offer (status is {contract.status.value})")
    adda_ids = list(dict.fromkeys(adda_ids))
    dumper_owner_ids = list(dict.fromkeys(dumper_owner_ids))
    if not adda_ids and not dumper_owner_ids:
        raise api_error(400, "NO_RECIPIENTS", "Select at least one Adda or Dumper Owner")

    required = data["required_dumpers"]
    remaining = contract_unallocated(db, contract)
    if remaining is not None and required > remaining:
        raise api_error(400, "EXCEEDS_REQUIREMENT",
                        f"Only {remaining} of the contract's {contract.required_dumpers} dumpers are still unallocated")

    addas = db.query(Adda).filter(Adda.id.in_(adda_ids), Adda.deleted_at.is_(None)).all() if adda_ids else []
    owners = (
        db.query(DumperOwner).filter(DumperOwner.id.in_(dumper_owner_ids), DumperOwner.deleted_at.is_(None)).all()
        if dumper_owner_ids else []
    )
    if len(addas) != len(adda_ids) or len(owners) != len(dumper_owner_ids):
        raise api_error(400, "INVALID_RECIPIENT", "One or more selected recipients do not exist")

    _validate_commission(data)

    offer = TransportOffer(
        offer_number=generate_offer_number(db),
        contract_id=contract.id,
        material_id=data.get("material_id") or contract.material_id,
        supplier_id=data.get("supplier_id") or contract.supplier_id,
        fuel_station_id=data.get("fuel_station_id"),
        loading_point=data.get("loading_point") or contract.loading_point,
        destination=data.get("destination") or contract.destination,
        quantity=data.get("quantity") if data.get("quantity") is not None else contract.quantity,
        quantity_unit=data.get("quantity_unit") or contract.quantity_unit,
        required_dumpers=required,
        rate=data["rate"],
        rate_unit=data.get("rate_unit") or OfferRateUnit.PER_DUMPER,
        commission_type=data.get("commission_type"),
        commission_amount=data.get("commission_amount"),
        commission_rate=data.get("commission_rate"),
        distance_km=data.get("distance_km"),
        fuel_limit_liters=data.get("fuel_limit_liters"),
        expected_loading_date=data.get("expected_loading_date") or contract.start_date,
        expires_at=data.get("expires_at"),
        terms=data.get("terms"),
        status=OfferStatus.OPEN,
        published_at=_now(),
        created_by=admin.id,
    )
    for a in addas:
        offer.recipients.append(OfferRecipient(recipient_type=OfferRecipientType.ADDA, adda_id=a.id))
    for o in owners:
        offer.recipients.append(OfferRecipient(recipient_type=OfferRecipientType.DUMPER_OWNER, dumper_owner_id=o.id))
    db.add(offer)
    db.flush()

    old = contract.status.value
    if contract.status in {ContractStatus.APPROVED, ContractStatus.ACTIVE}:
        contract.status = ContractStatus.PUBLISHED
    log_action(db, admin.id, "PUBLISH_OFFER", "contract", str(contract.id), old, contract.status.value,
               description=f"Offer {offer.offer_number} to {len(offer.recipients)} recipient(s)")
    log_action(db, admin.id, "CREATE", "transport_offer", str(offer.id), None, {
        "offer_number": offer.offer_number, "rate": float(offer.rate), "rate_unit": offer.rate_unit.value,
        "required_dumpers": required,
    })

    material = offer.material.name if offer.material else "material"
    for r in offer.recipients:
        notify(
            db, recipient_user_ids(db, r),
            f"New offer {offer.offer_number}: {required} dumper(s) of {material}",
            f"{offer.loading_point or '—'} → {offer.destination or '—'} · Rs. {float(offer.rate):,.0f} "
            f"{'per ton' if offer.rate_unit == OfferRateUnit.PER_TON else 'per dumper'}",
            link="/offers", category="offer",
        )
    return offer


def _validate_commission(data: dict) -> None:
    ctype = data.get("commission_type")
    if ctype is None:
        return
    if ctype == CommissionType.PERCENTAGE:
        rate = data.get("commission_rate")
        if rate is None or rate < 0 or rate > 1:
            raise api_error(400, "INVALID_COMMISSION", "Percentage commission must be between 0% and 100%")
    else:
        amount = data.get("commission_amount")
        if amount is None or amount < 0:
            raise api_error(400, "INVALID_COMMISSION", "Fixed commission must be zero or more")
        if amount > data["rate"] and data.get("rate_unit", OfferRateUnit.PER_DUMPER) == OfferRateUnit.PER_DUMPER:
            raise api_error(400, "INVALID_COMMISSION", "Commission cannot exceed the rate per dumper")


# ── Respond (Accept / Decline) ───────────────────────────────────────────────

def _available_dumper_count(db: Session, r: OfferRecipient) -> int:
    q = db.query(Dumper).filter(Dumper.deleted_at.is_(None), Dumper.is_active == True)  # noqa: E712
    if r.recipient_type == OfferRecipientType.ADDA:
        q = q.filter(Dumper.adda_id == r.adda_id)
    else:
        q = q.filter(Dumper.owner_id == r.dumper_owner_id)
    return q.count()


def respond(
    db: Session, offer_id: uuid.UUID, user: User, *, accept: bool,
    dumpers_offered: Optional[int], note: Optional[str],
) -> TransportOffer:
    offer = _lock_offer(db, offer_id)
    r = recipient_for_user(db, offer, user)
    if r is None:
        raise api_error(404, "NOT_FOUND", "Offer not found")
    if offer.status not in LIVE_OFFER_STATUSES:
        raise api_error(409, "OFFER_NOT_OPEN", "This offer is no longer open")
    if is_expired(offer):
        raise api_error(409, "OFFER_EXPIRED", "This offer has expired")
    if r.status in {OfferResponseStatus.CONFIRMED, OfferResponseStatus.NOT_SELECTED}:
        raise api_error(409, "ALREADY_FINALISED", "HDMC has already finalised your allocation for this offer")

    old = r.status.value
    if accept:
        open_slots = offer.required_dumpers - confirmed_total(offer)
        n = dumpers_offered or open_slots
        if n < 1:
            raise api_error(400, "INVALID_COUNT", "Offer at least one dumper")
        if n > open_slots:
            raise api_error(400, "EXCEEDS_REQUIREMENT", f"Only {open_slots} dumper(s) are still needed")
        available = _available_dumper_count(db, r)
        if n > available:
            raise api_error(400, "NOT_ENOUGH_DUMPERS", f"You have only {available} active dumper(s) registered")
        r.status = OfferResponseStatus.ACCEPTED
        r.dumpers_offered = n
    else:
        r.status = OfferResponseStatus.DECLINED
        r.dumpers_offered = None
    r.response_note = note
    r.responded_by = user.id
    r.responded_at = _now()
    log_action(db, user.id, "OFFER_RESPONSE", "transport_offer", str(offer.id), old, r.status.value,
               description=f"{r.recipient_name}: {r.status.value}" + (f" {r.dumpers_offered} dumper(s)" if accept else ""))
    notify(
        db, admin_user_ids(db),
        f"{r.recipient_name} {'accepted' if accept else 'declined'} offer {offer.offer_number}",
        f"Can supply {r.dumpers_offered} dumper(s)" if accept else (note or None),
        link="/offers", category="offer",
    )
    return offer


# ── Jeevay Rana Brothers confirms allocation ─────────────────────────────────────────────────

def confirm_allocation(
    db: Session, offer_id: uuid.UUID, recipient_id: uuid.UUID, dumpers: int, admin: User,
) -> TransportOffer:
    offer = _lock_offer(db, offer_id)
    r = next((x for x in offer.recipients if x.id == recipient_id), None)
    if r is None:
        raise api_error(404, "NOT_FOUND", "Recipient not found on this offer")
    if offer.status in {OfferStatus.CLOSED, OfferStatus.CANCELLED}:
        raise api_error(409, "OFFER_NOT_OPEN", "This offer is closed")
    if r.status not in {OfferResponseStatus.ACCEPTED, OfferResponseStatus.CONFIRMED}:
        raise api_error(400, "NOT_ACCEPTED", "Only a recipient who accepted can be allocated dumpers")
    if dumpers < 1:
        raise api_error(400, "INVALID_COUNT", "Allocate at least one dumper (or release the recipient instead)")
    others = confirmed_total(offer, excluding=r.id)
    if others + dumpers > offer.required_dumpers:
        raise api_error(400, "EXCEEDS_REQUIREMENT",
                        f"Only {offer.required_dumpers - others} dumper(s) remain unallocated on this offer")
    already = assigned_trip_count(db, r.id)
    if dumpers < already:
        raise api_error(400, "BELOW_ASSIGNED", f"{already} trip(s) are already assigned to this recipient")

    old = {"status": r.status.value, "dumpers_confirmed": r.dumpers_confirmed}
    r.status = OfferResponseStatus.CONFIRMED
    r.dumpers_confirmed = dumpers
    r.confirmed_by = admin.id
    r.confirmed_at = _now()
    refresh_offer_status(offer)

    contract = offer.contract
    if contract.status in {ContractStatus.PUBLISHED, ContractStatus.APPROVED, ContractStatus.ACTIVE}:
        log_action(db, admin.id, "STATUS_CHANGE", "contract", str(contract.id), contract.status.value, "ASSIGNED")
        contract.status = ContractStatus.ASSIGNED
        notify(db, contractor_user_ids(db, contract.contractor_id),
               f"Contract {contract.contract_number}: dumpers allocated",
               link="/contracts", category="contract")

    log_action(db, admin.id, "CONFIRM_ALLOCATION", "transport_offer", str(offer.id), old,
               {"status": r.status.value, "dumpers_confirmed": dumpers},
               description=f"{r.recipient_name}: {dumpers} dumper(s)")
    notify(
        db, recipient_user_ids(db, r),
        f"HDMC confirmed {dumpers} dumper(s) for offer {offer.offer_number}",
        "Assign your dumpers and drivers to get dispatch codes for fuel and loading.",
        link="/offers", category="offer",
    )
    return offer


def release_recipient(db: Session, offer_id: uuid.UUID, recipient_id: uuid.UUID, admin: User) -> TransportOffer:
    offer = _lock_offer(db, offer_id)
    r = next((x for x in offer.recipients if x.id == recipient_id), None)
    if r is None:
        raise api_error(404, "NOT_FOUND", "Recipient not found on this offer")
    if assigned_trip_count(db, r.id):
        raise api_error(400, "HAS_TRIPS", "Trips already exist for this recipient; cancel them first")
    old = r.status.value
    r.status = OfferResponseStatus.NOT_SELECTED
    r.dumpers_confirmed = 0
    refresh_offer_status(offer)
    log_action(db, admin.id, "RELEASE_RECIPIENT", "transport_offer", str(offer.id), old, "NOT_SELECTED",
               description=r.recipient_name)
    notify(db, recipient_user_ids(db, r), f"Offer {offer.offer_number}: not selected this time",
           link="/offers", category="offer")
    return offer


def close_offer(db: Session, offer_id: uuid.UUID, admin: User, *, cancel: bool) -> TransportOffer:
    offer = _lock_offer(db, offer_id)
    if offer.status in {OfferStatus.CLOSED, OfferStatus.CANCELLED}:
        raise api_error(409, "OFFER_NOT_OPEN", "This offer is already closed")
    if cancel and db.query(Trip.id).filter(
        Trip.offer_id == offer.id, Trip.deleted_at.is_(None), Trip.trip_status != TripStatus.CANCELLED,
    ).first():
        raise api_error(400, "HAS_TRIPS", "Trips exist for this offer; close it instead of cancelling")
    old = offer.status.value
    offer.status = OfferStatus.CANCELLED if cancel else OfferStatus.CLOSED
    for r in offer.recipients:
        if r.status in {OfferResponseStatus.PENDING, OfferResponseStatus.ACCEPTED}:
            r.status = OfferResponseStatus.NOT_SELECTED
            notify(db, recipient_user_ids(db, r),
                   f"Offer {offer.offer_number} was {'cancelled' if cancel else 'closed'} by HDMC",
                   link="/offers", category="offer")
        elif cancel and r.status == OfferResponseStatus.CONFIRMED:
            r.status = OfferResponseStatus.NOT_SELECTED
            r.dumpers_confirmed = 0
    log_action(db, admin.id, "STATUS_CHANGE", "transport_offer", str(offer.id), old, offer.status.value)
    return offer


# ── Assign dumpers -> trips ──────────────────────────────────────────────────

def assign_dumpers(
    db: Session, offer_id: uuid.UUID, recipient_id: uuid.UUID,
    assignments: list[dict], user: User,
) -> list[Trip]:
    offer = _lock_offer(db, offer_id)
    r = next((x for x in offer.recipients if x.id == recipient_id), None)
    if r is None:
        raise api_error(404, "NOT_FOUND", "Recipient not found on this offer")
    if user.role != UserRole.SUPER_ADMIN:
        mine = recipient_for_user(db, offer, user)
        if mine is None or mine.id != r.id:
            raise api_error(404, "NOT_FOUND", "Offer not found")
    if r.status != OfferResponseStatus.CONFIRMED:
        raise api_error(400, "NOT_CONFIRMED", "HDMC has not confirmed an allocation for you yet")
    if offer.status == OfferStatus.CANCELLED:
        raise api_error(409, "OFFER_NOT_OPEN", "This offer was cancelled")
    if not assignments:
        raise api_error(400, "NO_DUMPERS", "Select at least one dumper")

    dumper_ids = [a["dumper_id"] for a in assignments]
    if len(set(dumper_ids)) != len(dumper_ids):
        raise api_error(400, "DUPLICATE_DUMPER", "The same dumper is listed twice")
    already = assigned_trip_count(db, r.id)
    if already + len(assignments) > r.dumpers_confirmed:
        raise api_error(400, "EXCEEDS_ALLOCATION",
                        f"Allocation is {r.dumpers_confirmed} dumper(s); {already} already assigned")

    contract = offer.contract
    adda_manager_id = None
    if r.recipient_type == OfferRecipientType.ADDA:
        am = db.query(AddaManager).filter(
            AddaManager.adda_id == r.adda_id, AddaManager.is_active == True  # noqa: E712
        ).order_by(AddaManager.is_primary.desc()).first()
        adda_manager_id = am.id if am else None

    trips: list[Trip] = []
    for a in assignments:
        dumper = db.query(Dumper).filter(Dumper.id == a["dumper_id"], Dumper.deleted_at.is_(None)).first()
        if dumper is None or not dumper.is_active:
            raise api_error(400, "INVALID_DUMPER", "Dumper not found or inactive")
        belongs = (
            dumper.adda_id == r.adda_id if r.recipient_type == OfferRecipientType.ADDA
            else dumper.owner_id == r.dumper_owner_id
        )
        if not belongs:
            raise api_error(403, "NOT_YOUR_DUMPER", f"Dumper {dumper.vehicle_number} does not belong to {r.recipient_name}")
        ensure_dumper_free(db, dumper.id)

        driver_id = a.get("driver_id") or dumper.driver_id
        if driver_id:
            driver = db.query(Driver).filter(Driver.id == driver_id, Driver.deleted_at.is_(None)).first()
            if driver is None or driver.owner_id != dumper.owner_id:
                raise api_error(400, "INVALID_DRIVER", f"Driver must work for the owner of {dumper.vehicle_number}")
            busy = db.query(Trip.trip_number).filter(
                Trip.driver_id == driver.id, Trip.deleted_at.is_(None),
                Trip.trip_status.in_([TripStatus.ASSIGNED, TripStatus.BUILTY_ISSUED, TripStatus.LOADING,
                                      TripStatus.LOADED, TripStatus.ON_ROUTE]),
            ).first()
            if busy:
                raise api_error(409, "DRIVER_BUSY", f"Driver {driver.name} is already on trip {busy[0]}")
            driver.status = DriverStatus.ON_TRIP

        trip = Trip(
            trip_number=generate_trip_number(db),
            trip_date=offer.expected_loading_date or date.today(),
            contractor_id=contract.contractor_id,
            contract_id=contract.id,
            offer_id=offer.id,
            offer_recipient_id=r.id,
            adda_id=r.adda_id if r.recipient_type == OfferRecipientType.ADDA else dumper.adda_id,
            adda_manager_id=adda_manager_id,
            dumper_owner_id=dumper.owner_id,
            dumper_id=dumper.id,
            driver_id=driver_id,
            material_id=offer.material_id,
            supplier_id=offer.supplier_id,
            loading_point=offer.loading_point,
            destination=offer.destination,
            fare_rate=offer.rate,
            fare_rate_unit=offer.rate_unit.value,
            royalty_paid_by=contract.royalty_payer,
            royalty_status=RoyaltyStatus.PENDING,
            dispatch_code=generate_dispatch_code(db),
            fuel_station_id=offer.fuel_station_id,
            fuel_limit_liters=offer.fuel_limit_liters,
            trip_status=TripStatus.ASSIGNED,
            created_by=user.id,
        )
        recalculate_trip(trip)
        db.add(trip)
        db.flush()  # trip_number sequence + unique dispatch_code per iteration

        if offer.commission_type is not None and trip.gross_fare is not None:
            gross = Decimal(str(trip.gross_fare))
            amount = commission_for_fare(
                offer.commission_type.value, gross,
                fixed_amount=Decimal(str(offer.commission_amount)) if offer.commission_amount is not None else None,
                rate=Decimal(str(offer.commission_rate)) if offer.commission_rate is not None else None,
            )
            trip.commissions.append(Commission(
                gross_fare=gross, commission_type=offer.commission_type,
                commission_amount=amount, commission_rate=offer.commission_rate, net_fare=gross - amount,
            ))
            trip.commission_amount = amount
            recalculate_trip(trip)
        elif offer.commission_type is not None:
            # PER_TON fare: commission row is created now, amount follows the fare.
            trip.commissions.append(Commission(
                gross_fare=0, commission_type=offer.commission_type,
                commission_amount=offer.commission_amount or 0, commission_rate=offer.commission_rate, net_fare=0,
            ))
            if offer.commission_type == CommissionType.FIXED_AMOUNT:
                trip.commission_amount = offer.commission_amount

        dumper.status = DumperStatus.ASSIGNED
        log_action(db, user.id, "CREATE", "trip", str(trip.id), None, trip.trip_number,
                   description=f"From offer {offer.offer_number}, dispatch code {trip.dispatch_code}")

        code_msg = (f"Dispatch code {trip.dispatch_code} · {dumper.vehicle_number} · "
                    f"{offer.loading_point or '—'} → {offer.destination or '—'}")
        notify(db, recipient_user_ids(db, r), f"Trip {trip.trip_number} ready", code_msg,
               link=f"/trips/{trip.id}", category="dispatch")
        notify(db, driver_user_ids(db, driver_id), f"New trip assigned: {trip.trip_number}", code_msg,
               link=f"/trips/{trip.id}", category="dispatch")
        if offer.fuel_station_id:
            limit = f" · up to {float(offer.fuel_limit_liters):,.0f} L" if offer.fuel_limit_liters else ""
            notify(db, fuel_station_user_ids(db, offer.fuel_station_id),
                   f"Fuel authorised: {trip.dispatch_code}", f"Vehicle {dumper.vehicle_number}{limit}",
                   link="/fuel-station", category="dispatch")
        if offer.supplier_id:
            material = offer.material.name if offer.material else "material"
            notify(db, supplier_user_ids(db, offer.supplier_id),
                   f"Loading authorised: {trip.dispatch_code}", f"Vehicle {dumper.vehicle_number} · {material}",
                   link="/loadings", category="dispatch")
        trips.append(trip)

    notify(db, admin_user_ids(db), f"{r.recipient_name} assigned {len(trips)} dumper(s) on {offer.offer_number}",
           link="/offers", category="offer")
    return trips
