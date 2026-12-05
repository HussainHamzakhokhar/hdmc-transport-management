"""Report generation service — 14 report types."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.scoping import apply_trip_scope
from app.models.trip import Trip, PaymentStatus
from app.models.user import User

REPORT_TYPES = [
    "daily-trips",
    "monthly-trips",
    "contractor",
    "adda",
    "dumper-owner-statement",
    "dumper-performance",
    "royalty",
    "fuel",
    "commission",
    "payment",
    "outstanding-payments",
    "material-wise",
    "project-wise",
    "complete-financial",
]


def _money(value: Optional[float]) -> float:
    return float(value or 0)


def _filter_trips(trips: List[Trip], report_type: str) -> List[Trip]:
    if report_type == "outstanding-payments":
        return [t for t in trips if t.payment_status != PaymentStatus.PAID]
    return trips


def _build_rows(report_type: str, trips: List[Trip]) -> List[dict]:
    if report_type == "daily-trips":
        groups: dict[str, dict] = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.trip_date.isoformat()
            groups[key]["trip_date"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["trip_date"])

    if report_type == "monthly-trips":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.trip_date.strftime("%Y-%m")
            groups[key]["month"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["month"])

    if report_type == "contractor":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.contractor.name if t.contractor else "Unassigned"
            groups[key]["contractor"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["contractor"])

    if report_type == "adda":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.adda.name if t.adda else "Unassigned"
            groups[key]["adda"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["adda"])

    if report_type == "dumper-owner-statement":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.dumper_owner.name if t.dumper_owner else "Unassigned"
            groups[key]["dumper_owner"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["dumper_owner"])

    if report_type == "dumper-performance":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.dumper.vehicle_number if t.dumper else "Unassigned"
            groups[key]["vehicle_number"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["vehicle_number"])

    if report_type == "royalty":
        return [
            {
                "trip_number": t.trip_number,
                "trip_date": t.trip_date.isoformat(),
                "royalty_amount": _money(t.royalty_amount),
                "royalty_paid_by": t.royalty_paid_by.value if t.royalty_paid_by else "",
                "royalty_status": t.royalty_status.value,
            }
            for t in trips
        ]

    if report_type == "fuel":
        return [
            {
                "trip_number": t.trip_number,
                "trip_date": t.trip_date.isoformat(),
                "vehicle_number": t.dumper.vehicle_number if t.dumper else "",
                "fuel_amount": _money(t.fuel_amount),
            }
            for t in trips
        ]

    if report_type == "commission":
        return [
            {
                "trip_number": t.trip_number,
                "trip_date": t.trip_date.isoformat(),
                "contractor": t.contractor.name if t.contractor else "",
                "commission_amount": _money(t.commission_amount),
            }
            for t in trips
        ]

    if report_type == "payment":
        return [
            {
                "trip_number": t.trip_number,
                "trip_date": t.trip_date.isoformat(),
                "payment_status": t.payment_status.value,
                "net_payment": _money(t.net_dumper_payment),
            }
            for t in trips
        ]

    if report_type == "outstanding-payments":
        return [
            {
                "trip_number": t.trip_number,
                "trip_date": t.trip_date.isoformat(),
                "payment_status": t.payment_status.value,
                "net_payment": _money(t.net_dumper_payment),
                "outstanding": _money(t.net_dumper_payment),
            }
            for t in trips
        ]

    if report_type == "material-wise":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.material.name if t.material else "Unassigned"
            groups[key]["material"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["material"])

    if report_type == "project-wise":
        groups = defaultdict(lambda: {"trip_count": 0, "gross_fare": 0.0, "net_payment": 0.0})
        for t in trips:
            key = t.contract.contract_number if t.contract else "Unassigned"
            groups[key]["project"] = key
            groups[key]["trip_count"] += 1
            groups[key]["gross_fare"] += _money(t.gross_fare)
            groups[key]["net_payment"] += _money(t.net_dumper_payment)
        return sorted(groups.values(), key=lambda r: r["project"])

    # complete-financial and fallback
    return [
        {
            "trip_number": t.trip_number,
            "trip_date": t.trip_date.isoformat(),
            "status": t.trip_status.value,
            "gross_fare": _money(t.gross_fare),
            "commission": _money(t.commission_amount),
            "fuel": _money(t.fuel_amount),
            "royalty": _money(t.royalty_amount),
            "net_payment": _money(t.net_dumper_payment),
        }
        for t in trips
    ]


def _build_totals(report_type: str, rows: List[dict]) -> dict:
    if report_type in {
        "daily-trips", "monthly-trips", "contractor", "adda",
        "dumper-owner-statement", "dumper-performance", "material-wise", "project-wise",
    }:
        return {
            "trip_count": sum(r.get("trip_count", 0) for r in rows),
            "gross_fare": sum(r.get("gross_fare", 0) for r in rows),
            "net_payment": sum(r.get("net_payment", 0) for r in rows),
        }
    if report_type == "royalty":
        return {"royalty": sum(r.get("royalty_amount", 0) for r in rows)}
    if report_type == "fuel":
        return {"fuel": sum(r.get("fuel_amount", 0) for r in rows)}
    if report_type == "commission":
        return {"commission": sum(r.get("commission_amount", 0) for r in rows)}
    if report_type in {"payment", "outstanding-payments"}:
        return {"net_payment": sum(r.get("net_payment", 0) for r in rows)}
    return {
        "gross_fare": sum(r.get("gross_fare", 0) for r in rows),
        "net_payment": sum(r.get("net_payment", 0) for r in rows),
    }


def run_report(
    db: Session,
    report_type: str,
    *,
    requesting_user: User,
    filters: Optional[Dict[str, Any]] = None,
) -> dict:
    f = filters or {}
    q = apply_trip_scope(db.query(Trip), db, requesting_user=requesting_user)

    if f.get("date_from"):
        q = q.filter(Trip.trip_date >= f["date_from"])
    if f.get("date_to"):
        q = q.filter(Trip.trip_date <= f["date_to"])
    if f.get("contractor_id"):
        q = q.filter(Trip.contractor_id == f["contractor_id"])
    if f.get("adda_id"):
        q = q.filter(Trip.adda_id == f["adda_id"])

    trips = _filter_trips(q.limit(500).all(), report_type)
    rows = _build_rows(report_type, trips)
    if requesting_user.role.value != "SUPER_ADMIN":
        # Contractor identity is private to Jeevay Rana Brothers (and the contractor).
        for r in rows:
            if "contractor" in r:
                r["contractor"] = "—"

    return {
        "report_type": report_type,
        "generated_at": date.today().isoformat(),
        "row_count": len(rows),
        "rows": rows,
        "totals": _build_totals(report_type, rows),
    }
