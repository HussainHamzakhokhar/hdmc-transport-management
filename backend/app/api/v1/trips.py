"""Trip endpoints — core module with scoping, pagination, transitions."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.core.redaction import can_view_document_type, redact_trip
from app.core.scoping import get_adda_id_for_user, get_fuel_station_id_for_user, get_supplier_id_for_user
from app.models.driver import DriverStatus
from app.models.dumper import Dumper, DumperStatus
from app.models.payment import PartyType
from app.models.trip import Trip, TripStatus
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id, list_trips, soft_delete_trip
from app.schemas.trip import TripCreate, TripRead, TripUpdate, TripAggregateRead
from app.services.trip_service import ensure_dumper_free, generate_trip_number, recalculate_trip, transition_trip
from app.utils.audit import log_action

router = APIRouter(prefix="/trips", tags=["Trips"])


class TransitionRequest(BaseModel):
    to_status: TripStatus
    admin_override: bool = False


def _enrich(trip: Trip) -> dict:
    d = TripRead.model_validate(trip).model_dump()
    d["contractor_name"] = trip.contractor.name if trip.contractor else None
    d["adda_name"] = trip.adda.name if trip.adda else None
    d["dumper_owner_name"] = trip.dumper_owner.name if trip.dumper_owner else None
    d["vehicle_number"] = trip.dumper.vehicle_number if trip.dumper else None
    d["driver_name"] = trip.driver.name if trip.driver else None
    d["material_name"] = trip.material.name if trip.material else None
    d["supplier_name"] = trip.supplier.name if trip.supplier else None
    d["offer_number"] = trip.offer.offer_number if trip.offer else None
    d["fuel_station_name"] = trip.fuel_station.name if trip.fuel_station else None
    return d


def _read(trip: Trip, user) -> TripRead:
    return TripRead.model_validate(redact_trip(_enrich(trip), user.role))


def _visible_documents(db: Session, trip: Trip, user) -> list:
    docs = [d for d in (trip.documents or []) if d.deleted_at is None
            and can_view_document_type(user.role, d.document_type.value)]
    if user.role == UserRole.FUEL_PROVIDER:
        sid = get_fuel_station_id_for_user(db, user)
        own = {f.document_id for f in trip.fuel_records if sid and f.fuel_station_id == sid}
        docs = [d for d in docs if d.id in own or d.uploaded_by == user.id]
    elif user.role == UserRole.MATERIAL_PROVIDER:
        sid = get_supplier_id_for_user(db, user)
        own = {m.document_id for m in trip.material_loadings if sid and m.supplier_id == sid}
        own |= {r.document_id for r in trip.royalties if sid and r.supplier_id in (sid, None)}
        docs = [d for d in docs if d.id in own or d.uploaded_by == user.id]
    return docs


def _aggregate(trip: Trip, db: Session, user) -> dict:
    base = _enrich(trip)
    base["measurements"] = [
        {
            "id": str(m.id),
            "gross_weight_kg": m.gross_weight_kg,
            "tare_weight_kg": m.tare_weight_kg,
            "net_weight_kg": m.net_weight_kg,
            "net_tons": m.net_tons,
            "receipt_number": m.receipt_number,
            "weighbridge_name": m.weighbridge_name,
            "measurement_date": m.measurement_date.isoformat() if m.measurement_date else None,
            "verification_status": m.verification_status.value,
        }
        for m in (trip.measurements or []) if m.deleted_at is None
    ]
    base["royalties"] = [
        {"id": str(r.id), "amount": r.amount, "status": r.status.value, "deduct_from_fare": r.deduct_from_fare,
         "paid_by": r.paid_by.value if r.paid_by else None, "royalty_type": r.royalty_type, "rate": r.rate,
         "receipt_number": r.receipt_number, "payment_date": r.payment_date.isoformat() if r.payment_date else None,
         "document_id": str(r.document_id) if r.document_id else None}
        for r in (trip.royalties or []) if r.deleted_at is None
    ]
    fuel = [f for f in (trip.fuel_records or []) if f.deleted_at is None]
    if user.role == UserRole.FUEL_PROVIDER:
        sid = get_fuel_station_id_for_user(db, user)
        fuel = [f for f in fuel if sid and f.fuel_station_id == sid]
    base["fuel_records"] = [
        {"id": str(f.id), "fuel_amount": f.fuel_amount, "fuel_liters": f.fuel_liters,
         "fuel_station_name": f.fuel_station.name if f.fuel_station else None,
         "fuel_date": f.fuel_date.isoformat() if f.fuel_date else None, "receipt_number": f.receipt_number,
         "payer": f.payer.value, "deduct_from_fare": f.deduct_from_fare, "payment_status": f.payment_status.value,
         "confirmed": f.confirmed_at is not None, "fuel_station_id": str(f.fuel_station_id) if f.fuel_station_id else None,
         "document_id": str(f.document_id) if f.document_id else None}
        for f in fuel
    ]
    loads = [m for m in (trip.material_loadings or []) if m.deleted_at is None]
    if user.role == UserRole.MATERIAL_PROVIDER:
        sid = get_supplier_id_for_user(db, user)
        loads = [m for m in loads if sid and m.supplier_id == sid]
    base["material_loadings"] = [
        {"id": str(m.id), "quantity": m.quantity, "quantity_unit": m.quantity_unit,
         "amount": m.amount if user.role != UserRole.DRIVER else None,
         "deduct_from_fare": m.deduct_from_fare, "confirmed": m.confirmed_at is not None,
         "supplier_name": m.supplier.name if m.supplier else None, "receipt_number": m.receipt_number,
         "loading_date": m.loading_date.isoformat() if m.loading_date else None,
         "payment_status": m.payment_status.value, "document_id": str(m.document_id) if m.document_id else None}
        for m in loads
    ]
    base["commissions"] = [
        {"id": str(c.id), "commission_amount": c.commission_amount, "net_fare": c.net_fare,
         "commission_type": c.commission_type.value, "commission_rate": c.commission_rate}
        for c in (trip.commissions or []) if c.deleted_at is None
    ]
    base["reachings"] = [
        {"id": str(r.id), "status": r.status.value, "destination": r.destination,
         "receiver_name": r.receiver_name,
         "arrival_date": r.arrival_date.isoformat() if r.arrival_date else None,
         "received_quantity_tons": r.received_quantity_tons}
        for r in (trip.reachings or []) if r.deleted_at is None
    ]
    payments = [p for p in (trip.payments or []) if p.deleted_at is None]
    if user.role == UserRole.CONTRACTOR:
        payments = [p for p in payments if p.party_type == PartyType.CONTRACTOR]
    elif user.role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        payments = [p for p in payments if p.party_type in (PartyType.DUMPER_OWNER, PartyType.ADDA_MANAGER)]
    base["payments"] = [
        {
            "id": str(p.id),
            "party_type": p.party_type.value,
            "paid_amount": p.paid_amount,
            "net_amount": p.net_amount,
            "remaining_amount": p.remaining_amount,
            "payment_date": p.payment_date.isoformat() if p.payment_date else None,
            "reference_number": p.reference_number,
            "status": p.status.value,
        }
        for p in payments
    ]
    base["documents"] = [
        {"id": str(d.id), "document_type": d.document_type.value, "original_filename": d.original_filename,
         "created_at": d.created_at.isoformat() if d.created_at else None}
        for d in _visible_documents(db, trip, user)
    ]
    base["checks"] = trip_checks(trip)
    if trip.builty:
        base["builty"] = {
            "id": str(trip.builty.id),
            "builty_number": trip.builty.builty_number,
            "date": trip.builty.date.isoformat() if trip.builty.date else None,
        }
    if user.role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        from app.models.audit_log import AuditLog
        logs = (
            db.query(AuditLog)
            .filter(AuditLog.entity == "trip", AuditLog.entity_id == str(trip.id))
            .order_by(AuditLog.created_at.desc())
            .limit(50)
            .all()
        )
        base["audit_trail"] = [
            {
                "id": str(log.id),
                "action": log.action,
                "user_name": log.user.full_name if log.user else None,
                "old_value": log.old_value,
                "new_value": log.new_value,
                "description": log.description,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ]
    return redact_trip(base, user.role)


def trip_checks(trip: Trip) -> list[dict]:
    """The three sign-offs before a dumper is settled: the contract is issued,
    the pump confirmed the fuel, the material source confirmed the loading.
    state: ok | pending | none (nothing recorded yet)."""
    contract_ok = trip.contract_id is not None or trip.offer_id is not None
    checks = [{
        "key": "contract", "state": "ok" if contract_ok else "none",
        "detail": (trip.contract.contract_number if trip.contract else None),
    }]
    for key, records in (
        ("fuel", [f for f in trip.fuel_records if f.deleted_at is None]),
        ("material", [m for m in trip.material_loadings if m.deleted_at is None]),
    ):
        if not records:
            state = "none"
        elif all(r.confirmed_at is not None for r in records):
            state = "ok"
        else:
            state = "pending"
        checks.append({
            "key": key, "state": state,
            "confirmed": sum(1 for r in records if r.confirmed_at is not None), "total": len(records),
        })
    reaching = next((r for r in trip.reachings if r.deleted_at is None), None)
    if reaching is None:
        delivery = "none"
    elif reaching.status.value == "VERIFIED":
        delivery = "ok"
    elif reaching.contractor_confirmed_at is not None:
        delivery = "problem"  # contractor did not tick material and/or weight
    else:
        delivery = "pending"
    checks.append({
        "key": "delivery", "state": delivery,
        "material_ok": reaching.material_ok if reaching else None,
        "weight_ok": reaching.weight_ok if reaching else None,
        "remarks": reaching.contractor_remarks if reaching else None,
    })
    return checks


def _validate_weights_and_money(data: dict) -> None:
    for f in ("gross_weight_kg", "tare_weight_kg", "gross_fare", "commission_amount", "fuel_amount", "royalty_amount"):
        v = data.get(f)
        if v is not None and v < 0:
            raise HTTPException(status_code=400, detail=f"{f.replace('_', ' ')} cannot be negative")


@router.get("/", response_model=PaginatedResponse[TripRead])
def list_trips_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    trip_status: Optional[TripStatus] = None,
    contractor_id: Optional[uuid.UUID] = None,
    adda_id: Optional[uuid.UUID] = None,
    contract_id: Optional[uuid.UUID] = None,
    offer_id: Optional[uuid.UUID] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
):
    items, total = list_trips(
        db,
        requesting_user=current_user,
        page=page,
        page_size=page_size,
        search=search,
        trip_status=trip_status,
        contractor_id=contractor_id,
        adda_id=adda_id,
        contract_id=contract_id,
        offer_id=offer_id,
        date_from=date_from,
        date_to=date_to,
    )
    return PaginatedResponse(
        items=[_read(t, current_user) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=TripRead, status_code=status.HTTP_201_CREATED)
def create_trip(
    payload: TripCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Only adda managers can create trips")

    data = payload.model_dump(exclude={"trip_status"})
    if current_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, current_user)
        if aid is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to an adda")
        data["adda_id"] = aid  # never another adda's trip
        if payload.dumper_id:
            d = db.query(Dumper).filter(Dumper.id == payload.dumper_id, Dumper.deleted_at.is_(None)).first()
            if not d or d.adda_id != aid:
                raise HTTPException(status_code=403, detail="That dumper is not registered at your adda")
    _validate_weights_and_money(data)
    ensure_dumper_free(db, payload.dumper_id)
    if payload.dumper_id and not data.get("dumper_owner_id"):
        d = db.query(Dumper).filter(Dumper.id == payload.dumper_id).first()
        data["dumper_owner_id"] = d.owner_id if d else None

    trip = Trip(
        **data,
        trip_number=generate_trip_number(db),
        trip_status=TripStatus.DRAFT,
        created_by=current_user.id,
    )
    recalculate_trip(trip)
    db.add(trip)

    if payload.dumper_id:
        dumper = db.query(Dumper).filter(Dumper.id == payload.dumper_id).first()
        if dumper:
            dumper.status = DumperStatus.ASSIGNED

    db.flush()
    log_action(db, current_user.id, "CREATE", "trip", str(trip.id), None, trip.trip_number)
    db.commit()
    db.refresh(trip)
    trip = get_trip_by_id(db, trip.id, requesting_user=current_user)
    return _read(trip, current_user)


@router.get("/{trip_id}")
def get_trip(
    trip_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return _aggregate(trip, db, current_user)


@router.patch("/{trip_id}", response_model=TripRead)
def update_trip(
    trip_id: uuid.UUID,
    payload: TripUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Only Jeevay Rana Brothers and the adda manager can edit a trip")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    FINANCIAL_FIELDS = {"gross_fare", "commission_amount", "fuel_amount", "royalty_amount"}
    data = payload.model_dump(exclude_unset=True)
    data.pop("trip_status", None)
    if current_user.role == UserRole.ADDA_MANAGER:
        for locked in ("adda_id", "contractor_id", "contract_id"):
            data.pop(locked, None)
        if data.get("dumper_id"):
            d = db.query(Dumper).filter(Dumper.id == data["dumper_id"], Dumper.deleted_at.is_(None)).first()
            if not d or d.adda_id != trip.adda_id:
                raise HTTPException(status_code=403, detail="That dumper is not registered at your adda")
    if data.get("dumper_id") and data["dumper_id"] != trip.dumper_id:
        ensure_dumper_free(db, data["dumper_id"], exclude_trip_id=trip.id)
    _validate_weights_and_money(data)

    changed_financials = {
        f: {"old": getattr(trip, f), "new": data[f]}
        for f in FINANCIAL_FIELDS
        if f in data and getattr(trip, f) != data[f]
    }

    for field, value in data.items():
        setattr(trip, field, value)
    recalculate_trip(trip)

    if changed_financials:
        log_action(
            db, current_user.id, "UPDATE", "trip", str(trip.id),
            {k: float(v["old"]) if v["old"] is not None else None for k, v in changed_financials.items()},
            {k: float(v["new"]) if v["new"] is not None else None for k, v in changed_financials.items()},
        )
    db.commit()
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    return _read(trip, current_user)


@router.post("/{trip_id}/transition", response_model=TripRead)
def trip_transition(
    trip_id: uuid.UUID,
    body: TransitionRequest,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    # Jeevay Rana Brothers administrators can set the timeline to any step (forward or back).
    admin_override = current_user.role == UserRole.SUPER_ADMIN
    transition_trip(db, trip, body.to_status, user_id=current_user.id, admin_override=admin_override)
    if trip.dumper:
        s = body.to_status
        if s in {TripStatus.DRAFT, TripStatus.ASSIGNED, TripStatus.BUILTY_ISSUED}:
            trip.dumper.status = DumperStatus.ASSIGNED
        elif s in {TripStatus.LOADING, TripStatus.LOADED}:
            trip.dumper.status = DumperStatus.LOADING
        elif s == TripStatus.ON_ROUTE:
            trip.dumper.status = DumperStatus.ON_ROUTE
        else:  # reached, paid, completed or cancelled — dumper is free again
            trip.dumper.status = DumperStatus.AVAILABLE
            if trip.driver:
                trip.driver.status = DriverStatus.AVAILABLE
    db.commit()
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    return _read(trip, current_user)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(
    trip_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    trip = get_trip_by_id(db, trip_id, requesting_user=_admin)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.trip_status != TripStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Only DRAFT trips can be deleted")
    old_status = trip.trip_status.value
    soft_delete_trip(db, trip)
    log_action(db, _admin.id, "DELETE", "trip", str(trip.id), old_status, "CANCELLED")
    db.commit()
