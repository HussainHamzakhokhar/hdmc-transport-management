"""Role-specific dashboards (cached briefly) and their Excel export.

Every figure is computed inside the caller's own scope — a tenant dashboard
never shows an org-wide total."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser
from app.core.redis_client import cache_get, cache_set
from app.core.scoping import (
    apply_trip_scope,
    get_adda_id_for_user,
    get_contractor_id_for_user,
    get_dumper_owner_id_for_user,
    get_fuel_station_id_for_user,
    get_supplier_id_for_user,
)
from app.database import get_db
from app.models.adda import Adda
from app.models.contract import Contract, ContractStatus
from app.models.contractor import Contractor
from app.models.driver import Driver
from app.models.dumper import Dumper, DumperStatus
from app.models.dumper_owner import DumperOwner
from app.models.fuel import FuelRecord
from app.models.fuel_station import FuelStation
from app.models.material_loading import MaterialLoading
from app.models.material_supplier import MaterialSupplier
from app.models.offer import OfferRecipient, OfferResponseStatus, OfferStatus, TransportOffer
from app.models.trip import Trip, TripStatus, DUMPER_BUSY_STATUSES
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.dashboard import DashboardResponse, DashboardStats, RecentTripItem
from app.services.billing_service import list_bills, summarize

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

ACTIVE = {
    TripStatus.LOADING, TripStatus.LOADED, TripStatus.ON_ROUTE, TripStatus.REACHED,
    TripStatus.BUILTY_ISSUED, TripStatus.ASSIGNED,
}
REVIEW_STATUSES = [ContractStatus.SUBMITTED, ContractStatus.UNDER_REVIEW, ContractStatus.CLARIFICATION_REQUESTED]
ALLOCATING_STATUSES = [ContractStatus.APPROVED, ContractStatus.PUBLISHED, ContractStatus.ASSIGNED, ContractStatus.IN_PROGRESS]
OPEN_CONTRACT_STATUSES = REVIEW_STATUSES + ALLOCATING_STATUSES + [ContractStatus.DRAFT, ContractStatus.ACTIVE]
_NONE_ID = uuid.UUID(int=0)


def _count(q) -> int:
    return q.scalar() or 0


def _live(model):
    return model.deleted_at.is_(None)


def _entity_counts(db: Session, user: User, trip_query) -> dict:
    """Entity counts derived from the caller's own scope."""
    role = user.role
    if role == UserRole.SUPER_ADMIN:
        return {
            "total_contractors": _count(db.query(func.count(Contractor.id)).filter(_live(Contractor))),
            "total_addas": _count(db.query(func.count(Adda.id)).filter(_live(Adda))),
            "total_dumper_owners": _count(db.query(func.count(DumperOwner.id)).filter(_live(DumperOwner))),
            "total_dumpers": _count(db.query(func.count(Dumper.id)).filter(Dumper.is_active == True, _live(Dumper))),  # noqa: E712
            "total_drivers": _count(db.query(func.count(Driver.id)).filter(Driver.is_active == True, _live(Driver))),  # noqa: E712
            "total_contracts": _count(db.query(func.count(Contract.id)).filter(_live(Contract))),
            "total_material_providers": _count(db.query(func.count(MaterialSupplier.id)).filter(_live(MaterialSupplier))),
            "total_fuel_providers": _count(db.query(func.count(FuelStation.id)).filter(_live(FuelStation))),
        }
    if role == UserRole.DUMPER_OWNER:
        oid = get_dumper_owner_id_for_user(db, user)
        return {
            "total_dumper_owners": 1 if oid else 0,
            "total_addas": trip_query.with_entities(Trip.adda_id).filter(Trip.adda_id.isnot(None)).distinct().count(),
            "total_dumpers": _count(db.query(func.count(Dumper.id)).filter(Dumper.owner_id == oid, _live(Dumper))) if oid else 0,
            "total_drivers": _count(db.query(func.count(Driver.id)).filter(Driver.owner_id == oid, _live(Driver))) if oid else 0,
            "total_contracts": trip_query.with_entities(Trip.offer_id).filter(Trip.offer_id.isnot(None)).distinct().count(),
        }
    if role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, user)
        owners = db.query(Dumper.owner_id).filter(Dumper.adda_id == aid, _live(Dumper))
        return {
            "total_addas": 1 if aid else 0,
            "total_dumper_owners": owners.distinct().count() if aid else 0,
            "total_dumpers": _count(db.query(func.count(Dumper.id)).filter(Dumper.adda_id == aid, _live(Dumper))) if aid else 0,
            "total_drivers": _count(db.query(func.count(Driver.id)).filter(Driver.owner_id.in_(owners), _live(Driver))) if aid else 0,
            "total_contracts": trip_query.with_entities(Trip.offer_id).filter(Trip.offer_id.isnot(None)).distinct().count(),
        }
    if role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, user)
        q = db.query(func.count(Contract.id)).filter(Contract.contractor_id == cid, _live(Contract))
        return {
            "total_contractors": 1 if cid else 0,
            "total_contracts": _count(q) if cid else 0,
            "open_contracts": _count(q.filter(Contract.status.in_(OPEN_CONTRACT_STATUSES))) if cid else 0,
            "total_dumpers": trip_query.with_entities(Trip.dumper_id).filter(Trip.dumper_id.isnot(None)).distinct().count(),
        }
    return {}


def _fleet_dumpers(db: Session, user: User):
    if user.role == UserRole.DUMPER_OWNER:
        return db.query(Dumper).filter(Dumper.owner_id == get_dumper_owner_id_for_user(db, user), _live(Dumper))
    if user.role == UserRole.ADDA_MANAGER:
        return db.query(Dumper).filter(Dumper.adda_id == get_adda_id_for_user(db, user), _live(Dumper))
    if user.role == UserRole.SUPER_ADMIN:
        return db.query(Dumper).filter(_live(Dumper))
    return None


def _workflow_counts(db: Session, user: User) -> dict:
    role = user.role
    out: dict = {}
    if role == UserRole.SUPER_ADMIN:
        contracts = db.query(Contract).filter(_live(Contract))
        out["new_contracts"] = contracts.filter(Contract.status == ContractStatus.SUBMITTED).count()
        out["pending_contract_reviews"] = contracts.filter(Contract.status.in_(REVIEW_STATUSES)).count()
        out["active_offers"] = db.query(TransportOffer).filter(
            TransportOffer.status.in_([OfferStatus.OPEN, OfferStatus.PARTIALLY_ALLOCATED])).count()
        out["accepted_offers"] = db.query(OfferRecipient).join(TransportOffer).filter(
            OfferRecipient.status == OfferResponseStatus.ACCEPTED,
            TransportOffer.status.in_([OfferStatus.OPEN, OfferStatus.PARTIALLY_ALLOCATED])).count()
        unfilled = 0
        for c in contracts.filter(Contract.status.in_(ALLOCATING_STATUSES)).all():
            confirmed = sum(
                r.dumpers_confirmed for o in c.offers if o.status != OfferStatus.CANCELLED
                for r in o.recipients if r.status == OfferResponseStatus.CONFIRMED
            )
            unfilled += max((c.required_dumpers or 0) - confirmed, 0)
        out["unfilled_dumpers"] = unfilled
        out["pending_access_requests"] = db.query(User).filter(
            User.approval_status == ApprovalStatus.PENDING, _live(User)).count()

    if role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        if role == UserRole.ADDA_MANAGER:
            cond = OfferRecipient.adda_id == (get_adda_id_for_user(db, user) or _NONE_ID)
        else:
            cond = OfferRecipient.dumper_owner_id == (get_dumper_owner_id_for_user(db, user) or _NONE_ID)
        rows = db.query(OfferRecipient.status, TransportOffer.status).join(TransportOffer).filter(cond).all()
        out["offers_received"] = len(rows)
        out["offers_pending_response"] = sum(
            1 for r, o in rows if r == OfferResponseStatus.PENDING
            and o in (OfferStatus.OPEN, OfferStatus.PARTIALLY_ALLOCATED))
        out["offers_accepted"] = sum(1 for r, _ in rows if r in (OfferResponseStatus.ACCEPTED, OfferResponseStatus.CONFIRMED))
        out["offers_declined"] = sum(1 for r, _ in rows if r == OfferResponseStatus.DECLINED)
        out["offers_confirmed"] = sum(1 for r, _ in rows if r == OfferResponseStatus.CONFIRMED)

    fleet = _fleet_dumpers(db, user)
    if fleet is not None:
        dumpers = fleet.filter(Dumper.is_active == True).all()  # noqa: E712
        busy_ids = {
            t[0] for t in db.query(Trip.dumper_id).filter(
                Trip.dumper_id.in_([d.id for d in dumpers]) if dumpers else Trip.id.is_(None),
                Trip.deleted_at.is_(None),
                Trip.trip_status.in_([TripStatus(s) for s in DUMPER_BUSY_STATUSES]),
            ).all()
        }
        out["busy_dumpers"] = len(busy_ids)
        out["available_dumpers"] = sum(
            1 for d in dumpers if d.id not in busy_ids and d.status not in (DumperStatus.MAINTENANCE, DumperStatus.INACTIVE))

    if role in {UserRole.SUPER_ADMIN, UserRole.FUEL_PROVIDER}:
        fq = db.query(func.count(FuelRecord.id), func.coalesce(func.sum(FuelRecord.fuel_liters), 0),
                      func.coalesce(func.sum(FuelRecord.fuel_amount), 0)).filter(_live(FuelRecord))
        if role == UserRole.FUEL_PROVIDER:
            fq = fq.filter(FuelRecord.fuel_station_id == (get_fuel_station_id_for_user(db, user) or _NONE_ID))
        n, liters, amount = fq.one()
        out.update(fuel_transactions=n, fuel_liters=Decimal(str(liters)), fuel_amount=Decimal(str(amount)))

    if role in {UserRole.SUPER_ADMIN, UserRole.MATERIAL_PROVIDER}:
        mq = db.query(func.count(MaterialLoading.id), func.coalesce(func.sum(MaterialLoading.amount), 0)).filter(
            _live(MaterialLoading))
        if role == UserRole.MATERIAL_PROVIDER:
            mq = mq.filter(MaterialLoading.supplier_id == (get_supplier_id_for_user(db, user) or _NONE_ID))
        n, amount = mq.one()
        out.update(material_loadings=n, material_amount=Decimal(str(amount)))
    return out


def _build_stats(db: Session, user: User, trip_query) -> DashboardStats:
    today = date.today()
    stats = DashboardStats(
        **_entity_counts(db, user, trip_query),
        **_workflow_counts(db, user),
        total_trips=trip_query.count(),
        trips_today=trip_query.filter(Trip.trip_date == today).count(),
        active_trips=trip_query.filter(Trip.trip_status.in_(ACTIVE)).count(),
        completed_trips=trip_query.filter(Trip.trip_status.in_([TripStatus.COMPLETED, TripStatus.PAID])).count(),
        pending_trips=trip_query.filter(Trip.trip_status == TripStatus.DRAFT).count(),
        cancelled_trips=trip_query.filter(Trip.trip_status == TripStatus.CANCELLED).count(),
        payment_pending_trips=trip_query.filter(Trip.trip_status == TripStatus.PAYMENT_PENDING).count(),
    )
    if user.role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER, UserRole.CONTRACTOR}:
        fin = trip_query.filter(Trip.trip_status != TripStatus.CANCELLED).with_entities(
            func.coalesce(func.sum(Trip.gross_fare), 0),
            func.coalesce(func.sum(Trip.commission_amount), 0),
            func.coalesce(func.sum(Trip.fuel_amount), 0),
            func.coalesce(func.sum(Trip.royalty_amount), 0),
            func.coalesce(func.sum(Trip.net_dumper_payment), 0),
        ).one()
        if user.role != UserRole.CONTRACTOR:  # transporter money is internal to Jeevay Rana Brothers
            stats.total_gross_fare = Decimal(str(fin[0]))
            stats.total_commission = Decimal(str(fin[1]))
            stats.total_fuel = Decimal(str(fin[2]))
            stats.total_net_payments = Decimal(str(fin[4]))
        stats.total_royalty = Decimal(str(fin[3]))

    bills = list_bills(db, user)
    if bills:
        summary = summarize(bills)
        if user.role == UserRole.CONTRACTOR:
            stats.pending_payments_amount = Decimal(str(summary["receivable_outstanding"]))
            stats.paid_amount = Decimal(str(summary["receivable_received"]))
        else:
            stats.pending_payments_amount = Decimal(str(summary["payable_outstanding"]))
            stats.paid_amount = Decimal(str(summary["payable_paid"]))
            stats.receivable_outstanding = Decimal(str(summary["receivable_outstanding"]))
        stats.unpaid_bills = summary["unpaid_count"]
    return stats


_MONEY_HIDDEN = {UserRole.CONTRACTOR, UserRole.DRIVER, UserRole.FUEL_PROVIDER, UserRole.MATERIAL_PROVIDER}


def _recent(trip_query, user: User, limit=10):
    trips = trip_query.options(joinedload(Trip.dumper), joinedload(Trip.material)).order_by(
        Trip.trip_date.desc(), Trip.created_at.desc()).limit(limit).all()
    hide_money = user.role in _MONEY_HIDDEN
    return [
        RecentTripItem(
            id=str(t.id),
            trip_number=t.trip_number,
            builty_number=t.builty_number,
            trip_date=t.trip_date.isoformat(),
            vehicle_number=t.dumper.vehicle_number if t.dumper else None,
            material_name=t.material.name if t.material else None,
            loading_point=t.loading_point,
            destination=t.destination,
            trip_status=t.trip_status.value,
            gross_fare=None if hide_money else t.gross_fare,
            net_dumper_payment=None if hide_money else t.net_dumper_payment,
        )
        for t in trips
    ]


def build_dashboard(db: Session, user: User) -> DashboardResponse:
    q = apply_trip_scope(db.query(Trip).filter(Trip.deleted_at.is_(None)), db, requesting_user=user)
    return DashboardResponse(role=user.role.value, stats=_build_stats(db, user, q), recent_trips=_recent(q, user))


def _dashboard(db: Session, user: User, cache_key: str) -> DashboardResponse:
    cached = cache_get(cache_key)
    if cached:
        return DashboardResponse(**cached)
    resp = build_dashboard(db, user)
    cache_set(cache_key, resp.model_dump(mode="json"), ttl_seconds=30)
    return resp


@router.get("/me", response_model=DashboardResponse)
def my_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")


@router.get("/export")
def export_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """The signed-in user's dashboard as an Excel workbook (summary + the
    detail lists behind it), scoped and redacted exactly like the screen."""
    from app.services.dashboard_export_service import build_dashboard_workbook

    buffer = build_dashboard_workbook(db, current_user, build_dashboard(db, current_user))
    role = current_user.role.value.replace("_", "-").lower()
    filename = f"HDMC_{role}_dashboard_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/admin", response_model=DashboardResponse)
def admin_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=404, detail="Not found")
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")


@router.get("/adda", response_model=DashboardResponse)
def adda_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=404, detail="Not found")
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")


@router.get("/contractor", response_model=DashboardResponse)
def contractor_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.CONTRACTOR}:
        raise HTTPException(status_code=404, detail="Not found")
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")


@router.get("/dumper-owner", response_model=DashboardResponse)
def dumper_owner_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.DUMPER_OWNER}:
        raise HTTPException(status_code=404, detail="Not found")
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")


@router.get("/", response_model=DashboardResponse, include_in_schema=False)
def legacy_dashboard(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    return _dashboard(db, current_user, f"dash:me:{current_user.id}")
