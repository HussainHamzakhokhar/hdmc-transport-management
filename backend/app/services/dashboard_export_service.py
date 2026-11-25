"""Excel export of a user's dashboard: a Summary sheet with every figure on
their dashboard, plus the detail sheets behind it (trips, bills, offers,
contracts, fuel, loadings) — each scoped and redacted for the role exactly
as the screens are."""
from __future__ import annotations

import io
import uuid
from datetime import date, datetime
from typing import Any, Iterable, Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session, joinedload

from app.core.redaction import redact_trip
from app.core.scoping import apply_trip_scope, get_fuel_station_id_for_user, get_supplier_id_for_user
from app.models.contract import Contract
from app.models.fuel import FuelRecord
from app.models.material_loading import MaterialLoading
from app.models.trip import Trip
from app.models.user import User, UserRole
from app.schemas.dashboard import DashboardResponse
from app.services.billing_service import list_bills
from app.services.excel_service import (
    CURRENCY_FORMAT, HEADER_FILL, HEADER_FONT, THIN_BORDER, TOTAL_FILL, TOTAL_FONT,
)
from app.utils.excel_safety import neutralize_formulas

MAX_ROWS = 5000
_NONE = uuid.UUID(int=0)

# (stat key, label, is_money) per role — mirrors the dashboard screens.
_COMMON_TRIPS = [
    ("total_trips", "Total trips", False), ("trips_today", "Trips today", False),
    ("active_trips", "Active trips", False), ("completed_trips", "Completed trips", False),
]
_MONEY = [
    ("total_gross_fare", "Total fare", True), ("total_commission", "Commission", True),
    ("total_fuel", "Fuel deductions", True), ("total_royalty", "Royalty", True),
    ("total_net_payments", "Net dumper payments", True),
]
SUMMARY_FIELDS = {
    UserRole.SUPER_ADMIN: [
        ("total_contractors", "Contractors", False), ("total_addas", "Addas", False),
        ("total_dumper_owners", "Dumper owners", False), ("total_dumpers", "Dumpers", False),
        ("total_drivers", "Drivers", False), ("total_material_providers", "Material providers", False),
        ("total_fuel_providers", "Fuel providers", False), ("pending_access_requests", "Pending access requests", False),
        ("total_contracts", "Contracts", False), ("new_contracts", "New contracts", False),
        ("pending_contract_reviews", "Pending contract reviews", False), ("active_offers", "Active offers", False),
        ("accepted_offers", "Accepted offers awaiting confirmation", False),
        ("unfilled_dumpers", "Unfilled dumper requirements", False),
        *_COMMON_TRIPS, *_MONEY,
        ("fuel_transactions", "Fuel transactions", False), ("fuel_liters", "Fuel litres", False),
        ("fuel_amount", "Fuel amount", True), ("material_amount", "Material cost", True),
        ("pending_payments_amount", "Outstanding payables", True), ("paid_amount", "Paid", True),
        ("receivable_outstanding", "Outstanding from contractors", True), ("unpaid_bills", "Unpaid bills", False),
    ],
    UserRole.ADDA_MANAGER: [
        ("total_dumpers", "Dumpers", False), ("total_drivers", "Drivers", False),
        ("total_dumper_owners", "Dumper owners at this adda", False),
        ("available_dumpers", "Available dumpers", False), ("busy_dumpers", "Dumpers on trips", False),
        ("offers_received", "Offers received", False), ("offers_pending_response", "Offers awaiting your response", False),
        ("offers_accepted", "Offers accepted", False), ("offers_declined", "Offers declined", False),
        ("total_contracts", "Contracts undertaken", False), *_COMMON_TRIPS, *_MONEY,
        ("pending_payments_amount", "Outstanding to be paid", True), ("paid_amount", "Paid", True),
    ],
    UserRole.CONTRACTOR: [
        ("total_contracts", "My contracts", False), ("open_contracts", "Open contracts", False),
        *_COMMON_TRIPS, ("total_royalty", "Royalty on my trips", True),
        ("pending_payments_amount", "Amount due to HDMC", True), ("paid_amount", "Paid to HDMC", True),
    ],
    UserRole.DRIVER: [*_COMMON_TRIPS],
    UserRole.FUEL_PROVIDER: [
        ("fuel_transactions", "Fuel transactions", False), ("fuel_liters", "Litres supplied", False),
        ("fuel_amount", "Fuel amount", True), ("pending_payments_amount", "Outstanding from HDMC", True),
        ("paid_amount", "Paid by HDMC", True), ("unpaid_bills", "Unpaid bills", False),
    ],
    UserRole.MATERIAL_PROVIDER: [
        ("material_loadings", "Loadings", False), ("material_amount", "Material amount", True),
        *_COMMON_TRIPS, ("pending_payments_amount", "Outstanding from HDMC", True),
        ("paid_amount", "Paid by HDMC", True), ("unpaid_bills", "Unpaid bills", False),
    ],
}
SUMMARY_FIELDS[UserRole.DUMPER_OWNER] = [
    f for f in SUMMARY_FIELDS[UserRole.ADDA_MANAGER] if f[0] != "total_dumper_owners"
]

TRIP_COLUMNS = [
    ("trip_number", "Trip #"), ("trip_date", "Date"), ("dispatch_code", "Dispatch code"),
    ("builty_number", "Builty #"), ("contractor_name", "Contractor"), ("adda_name", "Adda"),
    ("dumper_owner_name", "Dumper owner"), ("vehicle_number", "Vehicle"), ("driver_name", "Driver"),
    ("material_name", "Material"), ("supplier_name", "Source"), ("loading_point", "From"),
    ("destination", "To"), ("net_tons", "Net tons"), ("gross_fare", "Fare (PKR)"),
    ("commission_amount", "Commission (PKR)"), ("fuel_amount", "Fuel (PKR)"),
    ("royalty_deducted", "Royalty deducted (PKR)"), ("material_deducted", "Material deducted (PKR)"),
    ("net_dumper_payment", "Net payment (PKR)"), ("royalty_amount", "Royalty (PKR)"),
    ("royalty_paid_by", "Royalty paid by"), ("trip_status", "Trip status"),
    ("reaching_status", "Reaching"), ("payment_status", "Payment"),
]


def _cell_value(v: Any) -> Any:
    if hasattr(v, "value") and not isinstance(v, (date, datetime)):
        return v.value
    if v is not None and v.__class__.__name__ == "Decimal":
        return float(v)
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    return v


def _sheet(wb: Workbook, title: str, heading: str, headers: list[str], rows: Iterable[list],
           money_cols: Optional[set[int]] = None, totals: Optional[dict[int, float]] = None) -> None:
    ws = wb.create_sheet(title)
    width = max(len(headers), 2)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=width)
    ws.cell(row=1, column=1, value="HUSSAIN DIGITAL MATERIAL CARRIAGE COMPANY (HDMC)").font = Font(bold=True, size=13, color="003366")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width)
    ws.cell(row=2, column=1, value=heading).font = Font(bold=True, size=11)
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=4, column=i, value=h)
        c.fill, c.font, c.border = HEADER_FILL, HEADER_FONT, THIN_BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(30, len(h) + 6))
    ws.freeze_panes = "A5"
    r = 4
    for r, row in enumerate(rows, start=5):
        for i, v in enumerate(row, start=1):
            c = ws.cell(row=r, column=i, value=_cell_value(v))
            c.border = THIN_BORDER
            if money_cols and i in money_cols and c.value is not None:
                c.number_format = CURRENCY_FORMAT
    if totals and r > 4:
        tr = r + 1
        ws.cell(row=tr, column=1, value="TOTAL").font = TOTAL_FONT
        for col, val in totals.items():
            c = ws.cell(row=tr, column=col, value=val)
            c.font, c.fill, c.number_format = TOTAL_FONT, TOTAL_FILL, CURRENCY_FORMAT


def _trip_dicts(db: Session, user: User) -> list[dict]:
    q = apply_trip_scope(db.query(Trip).filter(Trip.deleted_at.is_(None)), db, requesting_user=user).options(
        joinedload(Trip.contractor), joinedload(Trip.adda), joinedload(Trip.dumper_owner), joinedload(Trip.dumper),
        joinedload(Trip.driver), joinedload(Trip.material), joinedload(Trip.supplier),
    )
    out = []
    for t in q.order_by(Trip.trip_date.desc()).limit(MAX_ROWS).all():
        d = {
            "trip_number": t.trip_number, "trip_date": t.trip_date, "dispatch_code": t.dispatch_code,
            "builty_number": t.builty_number,
            "contractor_name": t.contractor.name if t.contractor else None,
            "adda_name": t.adda.name if t.adda else None,
            "dumper_owner_name": t.dumper_owner.name if t.dumper_owner else None,
            "vehicle_number": t.dumper.vehicle_number if t.dumper else None,
            "driver_name": t.driver.name if t.driver else None,
            "material_name": t.material.name if t.material else None,
            "supplier_name": t.supplier.name if t.supplier else None,
            "loading_point": t.loading_point, "destination": t.destination, "net_tons": t.net_tons,
            "gross_fare": t.gross_fare, "commission_amount": t.commission_amount, "fuel_amount": t.fuel_amount,
            "net_dumper_payment": t.net_dumper_payment, "royalty_amount": t.royalty_amount,
            "royalty_deducted": t.royalty_deducted, "material_deducted": t.material_deducted,
            "royalty_paid_by": t.royalty_paid_by, "trip_status": t.trip_status,
            "reaching_status": t.reaching_status, "payment_status": t.payment_status,
        }
        out.append(redact_trip(d, user.role))
    return out


def build_dashboard_workbook(db: Session, user: User, dashboard: DashboardResponse) -> io.BytesIO:
    wb = Workbook()
    wb.remove(wb.active)
    role = user.role
    role_label = role.value.replace("_", " ").title()
    stamp = f"{role_label} dashboard — {user.full_name} — generated {datetime.now().strftime('%d %b %Y %H:%M')}"

    stats = dashboard.stats.model_dump()
    fields = SUMMARY_FIELDS.get(role, _COMMON_TRIPS)
    _sheet(wb, "Summary", stamp, ["Figure", "Value"],
           ([label, stats.get(key)] for key, label, _ in fields),
           money_cols=None)
    ws = wb["Summary"]
    for i, (_, _, is_money) in enumerate(fields, start=5):
        if is_money:
            ws.cell(row=i, column=2).number_format = CURRENCY_FORMAT
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 22

    trips = _trip_dicts(db, user)
    cols = [(k, h) for k, h in TRIP_COLUMNS if any(k in t for t in trips)] if trips else \
        [(k, h) for k, h in TRIP_COLUMNS if k in redact_trip({k: None for k, _ in TRIP_COLUMNS}, role)]
    money = {i for i, (k, h) in enumerate(cols, start=1) if "PKR" in h}
    totals = {i: sum(float(t.get(cols[i - 1][0]) or 0) for t in trips) for i in money}
    _sheet(wb, "Trips", f"Trips — {len(trips)}", [h for _, h in cols],
           ([t.get(k) for k, _ in cols] for t in trips), money_cols=money, totals=totals)

    bills = list_bills(db, user)
    if bills or role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER,
                         UserRole.FUEL_PROVIDER, UserRole.MATERIAL_PROVIDER, UserRole.CONTRACTOR}:
        headers = ["Type", "Direction", "Trip #", "Date", "Dispatch code", "Vehicle", "Party", "Description",
                   "Amount (PKR)", "Paid (PKR)", "Outstanding (PKR)", "Status"]
        _sheet(wb, "Bills", "Bills / pay orders", headers, (
            [b["bill_type"], b["direction"], b["trip_number"], b["trip_date"], b["dispatch_code"],
             b["vehicle_number"], b["party_name"], b["description"], b["amount"], b["paid"],
             b["outstanding"], b["status"]] for b in bills
        ), money_cols={9, 10, 11}, totals={
            9: sum(b["amount"] for b in bills), 10: sum(b["paid"] for b in bills),
            11: sum(b["outstanding"] for b in bills)})

    if role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        from app.api.v1.offers import serialize
        from app.core.scoping import get_adda_id_for_user, get_dumper_owner_id_for_user
        from app.models.offer import OfferRecipient, TransportOffer

        q = db.query(TransportOffer)
        if role == UserRole.ADDA_MANAGER:
            q = q.filter(TransportOffer.id.in_(db.query(OfferRecipient.offer_id).filter(
                OfferRecipient.adda_id == (get_adda_id_for_user(db, user) or _NONE))))
        elif role == UserRole.DUMPER_OWNER:
            q = q.filter(TransportOffer.id.in_(db.query(OfferRecipient.offer_id).filter(
                OfferRecipient.dumper_owner_id == (get_dumper_owner_id_for_user(db, user) or _NONE))))
        offers = [serialize(db, o, user) for o in q.order_by(TransportOffer.created_at.desc()).limit(MAX_ROWS).all()]
        headers = ["Offer #", "Material", "From", "To", "Required dumpers", "Confirmed", "Remaining",
                   "Rate (PKR)", "Rate unit", "Loading date", "Status"]
        if role == UserRole.SUPER_ADMIN:
            headers += ["Contract #", "Contractor", "Recipients"]
        else:
            headers += ["My response", "Dumpers offered", "Dumpers confirmed"]

        def offer_row(o: dict) -> list:
            row = [o["offer_number"], o["material_name"], o["loading_point"], o["destination"], o["required_dumpers"],
                   o["confirmed_dumpers"], o["remaining_dumpers"], o["rate"], o["rate_unit"],
                   o["expected_loading_date"], o["status"]]
            if role == UserRole.SUPER_ADMIN:
                row += [o["contract_number"], o["contractor_name"],
                        "; ".join(f"{r['name']}: {r['status']} ({r['dumpers_confirmed']})" for r in o["recipients"])]
            else:
                mr = o.get("my_response") or {}
                row += [mr.get("status"), mr.get("dumpers_offered"), mr.get("dumpers_confirmed")]
            return row
        _sheet(wb, "Offers", "Transportation offers", headers, (offer_row(o) for o in offers), money_cols={8})

    if role in {UserRole.SUPER_ADMIN, UserRole.CONTRACTOR}:
        from app.repositories.contract_repo import _scope
        q = _scope(db, db.query(Contract).filter(Contract.deleted_at.is_(None)), requesting_user=user).options(
            joinedload(Contract.contractor), joinedload(Contract.material))
        contracts = q.order_by(Contract.created_at.desc()).limit(MAX_ROWS).all()
        headers = ["Contract #", "Project", "Material", "From", "To", "Required dumpers", "Quantity",
                   "Fare per trip (PKR)", "Royalty paid by", "Start", "End", "Status"]
        if role == UserRole.SUPER_ADMIN:
            headers.insert(1, "Contractor")

        def contract_row(c: Contract) -> list:
            row = [c.contract_number, c.project_name, c.material.name if c.material else None, c.loading_point,
                   c.destination, c.required_dumpers,
                   f"{float(c.quantity):,.2f} {c.quantity_unit or ''}".strip() if c.quantity is not None else None,
                   c.fare_per_trip, c.royalty_payer, c.start_date, c.end_date, c.status]
            if role == UserRole.SUPER_ADMIN:
                row.insert(1, c.contractor.name if c.contractor else None)
            return row
        _sheet(wb, "Contracts", "Contracts", headers, (contract_row(c) for c in contracts),
               money_cols={9 if role == UserRole.SUPER_ADMIN else 8})

    if role in {UserRole.SUPER_ADMIN, UserRole.FUEL_PROVIDER, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        q = db.query(FuelRecord).filter(FuelRecord.deleted_at.is_(None)).options(
            joinedload(FuelRecord.trip), joinedload(FuelRecord.fuel_station))
        if role == UserRole.FUEL_PROVIDER:
            q = q.filter(FuelRecord.fuel_station_id == (get_fuel_station_id_for_user(db, user) or _NONE))
        elif role != UserRole.SUPER_ADMIN:
            q = q.filter(FuelRecord.trip_id.in_(apply_trip_scope(db.query(Trip.id), db, requesting_user=user)))
        fuel = q.order_by(FuelRecord.created_at.desc()).limit(MAX_ROWS).all()
        headers = ["Date", "Trip #", "Dispatch code", "Vehicle", "Station", "Litres", "Amount (PKR)",
                   "Receipt #", "Deducted from fare", "Payment status", "Paid (PKR)"]
        _sheet(wb, "Fuel", "Fuel transactions", headers, (
            [f.fuel_date, f.trip.trip_number if f.trip else None, f.trip.dispatch_code if f.trip else None,
             f.vehicle_number, f.fuel_station.name if f.fuel_station else f.fuel_provider, f.fuel_liters,
             f.fuel_amount, f.receipt_number, "Yes" if f.deduct_from_fare else "No", f.payment_status,
             f.paid_amount] for f in fuel
        ), money_cols={7, 11}, totals={7: sum(float(f.fuel_amount or 0) for f in fuel),
                                       11: sum(float(f.paid_amount or 0) for f in fuel)})

    if role in {UserRole.SUPER_ADMIN, UserRole.MATERIAL_PROVIDER}:
        q = db.query(MaterialLoading).filter(MaterialLoading.deleted_at.is_(None)).options(
            joinedload(MaterialLoading.trip).joinedload(Trip.dumper), joinedload(MaterialLoading.supplier),
            joinedload(MaterialLoading.material))
        if role == UserRole.MATERIAL_PROVIDER:
            q = q.filter(MaterialLoading.supplier_id == (get_supplier_id_for_user(db, user) or _NONE))
        loads = q.order_by(MaterialLoading.created_at.desc()).limit(MAX_ROWS).all()
        headers = ["Date", "Trip #", "Dispatch code", "Vehicle", "Source", "Material", "Quantity", "Unit",
                   "Amount (PKR)", "Receipt #", "Payment status", "Paid (PKR)"]
        _sheet(wb, "Material loadings", "Material loadings", headers, (
            [m.loading_date, m.trip.trip_number if m.trip else None, m.trip.dispatch_code if m.trip else None,
             m.trip.dumper.vehicle_number if m.trip and m.trip.dumper else None,
             m.supplier.name if m.supplier else None, m.material.name if m.material else None,
             m.quantity, m.quantity_unit, m.amount, m.receipt_number, m.payment_status, m.paid_amount]
            for m in loads
        ), money_cols={9, 12}, totals={9: sum(float(m.amount or 0) for m in loads)})

    buffer = io.BytesIO()
    neutralize_formulas(wb)
    wb.save(buffer)
    buffer.seek(0)
    return buffer
