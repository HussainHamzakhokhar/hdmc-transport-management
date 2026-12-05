"""Bills / pay orders — one consolidated list of what Jeevay Rana Brothers owes and is owed.

Rows are derived from the financial records (never stored twice):
- TRANSPORTER  dumper settlement per trip = net dumper payment
               (gross fare − commission − fuel − royalty − material deducted),
               paid via Payments
- FUEL         each pump fuel record Jeevay Rana Brothers must pay the station
- ROYALTY      each royalty Jeevay Rana Brothers pays the material source (option A)
- MATERIAL     each material loading Jeevay Rana Brothers pays the source for
- CONTRACTOR   receivable: the fare Jeevay Rana Brothers quoted the contractor per trip

Jeevay Rana Brothers pays the pump and the material source (their own rows) and recovers
those amounts from the transporter's settlement — each is deducted exactly
once, via the trip's fuel_amount / royalty_deducted / material_deducted.
A royalty the contractor pays the source directly is never deducted.
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.core.errors import api_error
from app.core.scoping import apply_trip_scope, get_fuel_station_id_for_user, get_supplier_id_for_user
from app.models.fuel import FuelPayer, FuelRecord
from app.models.material_loading import MaterialLoading
from app.models.payment import Payment, PartyType, PaymentMethod
from app.models.royalty import Royalty
from app.models.trip import PaymentStatus, RoyaltyPaidBy, RoyaltyStatus, Trip, TripStatus
from app.models.user import User, UserRole
from app.services.calculation_service import settlement_status
from app.utils.audit import log_action

_NONE = uuid.UUID(int=0)
BILL_TYPES = ("TRANSPORTER", "FUEL", "ROYALTY", "MATERIAL", "CONTRACTOR")
TRANSPORTER_PARTIES = (PartyType.DUMPER_OWNER, PartyType.ADDA_MANAGER)

_ROLE_BILL_TYPES = {
    UserRole.SUPER_ADMIN: set(BILL_TYPES),
    UserRole.ADDA_MANAGER: {"TRANSPORTER"},
    UserRole.DUMPER_OWNER: {"TRANSPORTER"},
    UserRole.FUEL_PROVIDER: {"FUEL"},
    UserRole.MATERIAL_PROVIDER: {"ROYALTY", "MATERIAL"},
    UserRole.CONTRACTOR: {"CONTRACTOR"},
}


def _d(v) -> Decimal:
    return Decimal(str(v or 0))


def _paid_by_party(trip: Trip, parties) -> Decimal:
    return sum(
        (_d(p.paid_amount) for p in trip.payments if p.deleted_at is None and p.party_type in parties),
        Decimal("0"),
    )


def update_trip_payment_status(trip: Trip) -> None:
    """Trip payment status = dumper settlement paid vs. net dumper payment.
    Several partial payments add up; contractor receipts don't count."""
    paid = _paid_by_party(trip, TRANSPORTER_PARTIES)
    due = _d(trip.net_dumper_payment)
    if due <= 0:
        due = max((_d(p.net_amount) for p in trip.payments if p.party_type in TRANSPORTER_PARTIES), default=Decimal("0"))
    trip.payment_status = PaymentStatus(settlement_status(due, paid))


def settlement_description(t: Trip) -> str:
    parts = [f"Fare {float(_d(t.gross_fare)):,.0f}"]
    for label, v in (("commission", t.commission_amount), ("fuel", t.fuel_amount),
                     ("royalty", t.royalty_deducted), ("material", t.material_deducted)):
        if _d(v) > 0:
            parts.append(f"{label} {float(_d(v)):,.0f}")
    return "Dumper settlement: " + " − ".join(parts)


def delivery_confirmed(trip: Trip) -> bool:
    """The contractor ticked both delivery checks (material OK, weight complete)."""
    from app.models.trip import ReachingStatus
    return trip.reaching_status == ReachingStatus.VERIFIED


def complete_if_settled(db: Session, trip: Trip, user_id) -> None:
    """Once the dumper's pay order is fully paid the trip moves on by itself:
    to COMPLETED when the contractor has confirmed delivery, else to PAID."""
    from app.services.trip_service import STATUS_ORDER, transition_trip
    if trip.payment_status != PaymentStatus.PAID or trip.trip_status in {TripStatus.CANCELLED, TripStatus.COMPLETED}:
        return
    target = TripStatus.COMPLETED if delivery_confirmed(trip) else TripStatus.PAID
    if STATUS_ORDER.index(trip.trip_status) >= STATUS_ORDER.index(target):
        return
    transition_trip(db, trip, target, user_id=user_id, admin_override=True)
    if trip.dumper and trip.dumper.status != "AVAILABLE":
        from app.models.dumper import DumperStatus
        trip.dumper.status = DumperStatus.AVAILABLE


def _row(bill_type, ref_id, trip: Trip, party_type, party_id, party_name, description, amount, paid, *,
         direction="PAYABLE", receipt_document_id=None) -> dict:
    amount, paid = _d(amount), _d(paid)
    outstanding = max(amount - paid, Decimal("0"))
    return {
        "bill_id": f"{bill_type}:{ref_id}",
        "bill_type": bill_type,
        "direction": direction,
        "ref_id": str(ref_id),
        "trip_id": str(trip.id),
        "trip_number": trip.trip_number,
        "trip_date": trip.trip_date.isoformat() if trip.trip_date else None,
        "dispatch_code": trip.dispatch_code,
        "vehicle_number": trip.dumper.vehicle_number if trip.dumper else None,
        "party_type": party_type,
        "party_id": str(party_id) if party_id else None,
        "party_name": party_name,
        "description": description,
        "amount": float(amount),
        "paid": float(paid),
        "outstanding": float(outstanding),
        "status": settlement_status(amount, paid),
        "receipt_document_id": str(receipt_document_id) if receipt_document_id else None,
    }


def list_bills(
    db: Session, user: User, *, bill_type: Optional[str] = None, status: Optional[str] = None,
    date_from: Optional[date] = None, date_to: Optional[date] = None,
) -> list[dict]:
    allowed = _ROLE_BILL_TYPES.get(user.role, set())
    types = allowed if not bill_type else allowed & {bill_type}
    if not types:
        return []

    q = apply_trip_scope(db.query(Trip), db, requesting_user=user).filter(
        Trip.deleted_at.is_(None), Trip.trip_status != TripStatus.CANCELLED,
    ).options(
        joinedload(Trip.dumper), joinedload(Trip.dumper_owner), joinedload(Trip.adda),
        joinedload(Trip.contractor), joinedload(Trip.contract), joinedload(Trip.payments),
        joinedload(Trip.supplier),
    )
    if date_from:
        q = q.filter(Trip.trip_date >= date_from)
    if date_to:
        q = q.filter(Trip.trip_date <= date_to)
    trips = q.order_by(Trip.trip_date.desc(), Trip.created_at.desc()).all()
    trip_ids = [t.id for t in trips]
    by_id = {t.id: t for t in trips}
    rows: list[dict] = []

    if "TRANSPORTER" in types:
        for t in trips:
            if t.net_dumper_payment is None:
                continue
            if t.dumper_owner:
                ptype, pid, pname = "DUMPER_OWNER", t.dumper_owner_id, t.dumper_owner.name
            else:
                ptype, pid, pname = "ADDA_MANAGER", t.adda_id, t.adda.name if t.adda else None
            row = _row(
                "TRANSPORTER", t.id, t, ptype, pid, pname, settlement_description(t),
                t.net_dumper_payment, _paid_by_party(t, TRANSPORTER_PARTIES),
            )
            # Pay order is ready once the contractor confirmed the delivery.
            row["delivery_confirmed"] = delivery_confirmed(t)
            rows.append(row)

    if "CONTRACTOR" in types:
        for t in trips:
            fare = t.contract.fare_per_trip if t.contract else None
            if fare is None:
                continue
            rows.append(_row(
                "CONTRACTOR", t.id, t, "CONTRACTOR", t.contractor_id, t.contractor.name if t.contractor else None,
                f"Contract {t.contract.contract_number} fare per trip", fare,
                _paid_by_party(t, (PartyType.CONTRACTOR,)), direction="RECEIVABLE",
            ))

    if trip_ids and "FUEL" in types:
        fq = db.query(FuelRecord).options(joinedload(FuelRecord.fuel_station)).filter(
            FuelRecord.trip_id.in_(trip_ids), FuelRecord.deleted_at.is_(None),
            FuelRecord.payer == FuelPayer.HDMC, FuelRecord.fuel_station_id.isnot(None),
        )
        if user.role == UserRole.FUEL_PROVIDER:
            fq = fq.filter(FuelRecord.fuel_station_id == (get_fuel_station_id_for_user(db, user) or _NONE))
        for f in fq.all():
            liters = f" · {float(f.fuel_liters):,.1f} L" if f.fuel_liters else ""
            rows.append(_row(
                "FUEL", f.id, by_id[f.trip_id], "FUEL_PROVIDER", f.fuel_station_id,
                f.fuel_station.name if f.fuel_station else None,
                f"Fuel{liters}" + (f" · receipt {f.receipt_number}" if f.receipt_number else ""),
                f.fuel_amount, f.paid_amount, receipt_document_id=f.document_id,
            ))

    supplier_filter = (
        (get_supplier_id_for_user(db, user) or _NONE) if user.role == UserRole.MATERIAL_PROVIDER else None
    )
    if trip_ids and "ROYALTY" in types:
        rq = db.query(Royalty).filter(
            Royalty.trip_id.in_(trip_ids), Royalty.deleted_at.is_(None), Royalty.paid_by == RoyaltyPaidBy.HDMC,
        )
        if supplier_filter is not None:
            # trips are already scoped to this source; legacy rows have no supplier_id
            rq = rq.filter((Royalty.supplier_id == supplier_filter) | Royalty.supplier_id.is_(None))
        for r in rq.all():
            t = by_id[r.trip_id]
            sid = r.supplier_id or t.supplier_id
            sname = t.supplier.name if t.supplier and t.supplier.id == sid else None
            paid = r.amount if r.status == RoyaltyStatus.PAID else 0
            rows.append(_row(
                "ROYALTY", r.id, t, "MATERIAL_PROVIDER", sid, sname,
                "Royalty" + (f" · receipt {r.receipt_number}" if r.receipt_number else ""),
                r.amount, paid, receipt_document_id=r.document_id,
            ))

    if trip_ids and "MATERIAL" in types:
        mq = db.query(MaterialLoading).options(joinedload(MaterialLoading.supplier)).filter(
            MaterialLoading.trip_id.in_(trip_ids), MaterialLoading.deleted_at.is_(None),
            MaterialLoading.payer == RoyaltyPaidBy.HDMC, MaterialLoading.amount.isnot(None),
        )
        if supplier_filter is not None:
            mq = mq.filter(MaterialLoading.supplier_id == supplier_filter)
        for m in mq.all():
            qty = f" · {float(m.quantity):,.2f} {m.quantity_unit or ''}" if m.quantity else ""
            rows.append(_row(
                "MATERIAL", m.id, by_id[m.trip_id], "MATERIAL_PROVIDER", m.supplier_id,
                m.supplier.name if m.supplier else None, f"Material{qty}",
                m.amount, m.paid_amount, receipt_document_id=m.document_id,
            ))

    if status == "UNPAID":
        rows = [r for r in rows if r["status"] != "PAID"]
    elif status:
        rows = [r for r in rows if r["status"] == status]
    return rows


def summarize(rows: list[dict]) -> dict:
    payable = [r for r in rows if r["direction"] == "PAYABLE"]
    receivable = [r for r in rows if r["direction"] == "RECEIVABLE"]
    return {
        "payable_total": sum(r["amount"] for r in payable),
        "payable_paid": sum(r["paid"] for r in payable),
        "payable_outstanding": sum(r["outstanding"] for r in payable),
        "receivable_total": sum(r["amount"] for r in receivable),
        "receivable_received": sum(r["paid"] for r in receivable),
        "receivable_outstanding": sum(r["outstanding"] for r in receivable),
        "count": len(rows),
        "unpaid_count": sum(1 for r in rows if r["status"] != "PAID"),
    }


def set_bill_paid(
    db: Session, admin: User, bill_type: str, ref_id: uuid.UUID, *, paid: bool,
    reference_number: Optional[str] = None, payment_method: Optional[PaymentMethod] = None,
) -> None:
    """The pay-order tick mark. Ticking records full payment of what is still
    outstanding; un-ticking is allowed for fuel/royalty/material flags but not
    for settlements backed by Payment records (reverse those on Payments)."""
    today = date.today()
    if bill_type in {"TRANSPORTER", "CONTRACTOR"}:
        if not paid:
            raise api_error(400, "USE_PAYMENTS", "Payments already recorded can't be un-ticked; adjust them on the Payments page")
        trip = db.query(Trip).options(joinedload(Trip.payments), joinedload(Trip.dumper_owner),
                                      joinedload(Trip.adda), joinedload(Trip.contract), joinedload(Trip.contractor)
                                      ).filter(Trip.id == ref_id, Trip.deleted_at.is_(None)).first()
        if not trip:
            raise api_error(404, "NOT_FOUND", "Trip not found")
        if bill_type == "TRANSPORTER":
            due = _d(trip.net_dumper_payment)
            already = _paid_by_party(trip, TRANSPORTER_PARTIES)
            if trip.dumper_owner_id:
                ptype, pid, pname = PartyType.DUMPER_OWNER, trip.dumper_owner_id, trip.dumper_owner.name
            else:
                ptype, pid, pname = PartyType.ADDA_MANAGER, trip.adda_id, trip.adda.name if trip.adda else None
            gross = _d(trip.gross_fare)
            deductions = (_d(trip.commission_amount) + _d(trip.fuel_amount)
                          + _d(trip.royalty_deducted) + _d(trip.material_deducted))
        else:
            due = _d(trip.contract.fare_per_trip if trip.contract else 0)
            already = _paid_by_party(trip, (PartyType.CONTRACTOR,))
            ptype, pid, pname = PartyType.CONTRACTOR, trip.contractor_id, trip.contractor.name if trip.contractor else None
            gross, deductions = due, Decimal("0")
        outstanding = due - already
        if outstanding <= 0:
            raise api_error(400, "ALREADY_PAID", "Nothing is outstanding on this bill")
        payment = Payment(
            trip_id=trip.id, party_type=ptype, party_id=pid, party_name=pname,
            gross_amount=gross, deductions=deductions, net_amount=due,
            paid_amount=outstanding, remaining_amount=Decimal("0"),
            payment_date=today, payment_method=payment_method, reference_number=reference_number,
            status=PaymentStatus.PAID, recorded_by=admin.id, notes="Marked paid from Bills / Pay Orders",
        )
        db.add(payment)
        db.flush()
        trip.payments.append(payment)
        if bill_type == "TRANSPORTER":
            update_trip_payment_status(trip)
            complete_if_settled(db, trip, admin.id)
        log_action(db, admin.id, "MARK_PAID", "payment", str(payment.id), None, float(outstanding),
                   description=f"{bill_type} bill for trip {trip.trip_number}")
        log_action(db, admin.id, "MARK_PAID", "trip", str(trip.id), None, float(outstanding),
                   description=f"{bill_type} bill settled")
        return

    model = {"FUEL": FuelRecord, "ROYALTY": Royalty, "MATERIAL": MaterialLoading}.get(bill_type)
    if model is None:
        raise api_error(400, "INVALID_BILL", "Unknown bill type")
    rec = db.query(model).filter(model.id == ref_id, model.deleted_at.is_(None)).first()
    if not rec:
        raise api_error(404, "NOT_FOUND", "Bill not found")

    if bill_type == "ROYALTY":
        old = rec.status.value
        rec.status = RoyaltyStatus.PAID if paid else RoyaltyStatus.PENDING
        rec.payment_date = today if paid else None
        if reference_number:
            rec.receipt_number = reference_number
        trip = db.query(Trip).filter(Trip.id == rec.trip_id).first()
        if trip:
            live = [r for r in trip.royalties if r.deleted_at is None]
            trip.royalty_status = (
                RoyaltyStatus.PAID if live and all(r.status == RoyaltyStatus.PAID for r in live) else RoyaltyStatus.PENDING
            )
        log_action(db, admin.id, "MARK_PAID" if paid else "MARK_UNPAID", "royalty", str(rec.id), old, rec.status.value)
        return

    amount = rec.fuel_amount if bill_type == "FUEL" else rec.amount
    old = {"paid_amount": float(_d(rec.paid_amount)), "status": rec.payment_status.value}
    rec.paid_amount = _d(amount) if paid else Decimal("0")
    rec.payment_status = PaymentStatus.PAID if paid else PaymentStatus.PENDING
    rec.paid_date = today if paid else None
    log_action(db, admin.id, "MARK_PAID" if paid else "MARK_UNPAID", "fuel" if bill_type == "FUEL" else "material_loading",
               str(rec.id), old, {"paid_amount": float(rec.paid_amount), "status": rec.payment_status.value})
