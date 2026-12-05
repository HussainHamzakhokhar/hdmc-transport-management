"""The deal between a Contractor and Jeevay Rana Brothers — what was agreed, what is due for
the trips delivered so far, what was received, and both sides' payment ticks.
Exportable to Excel for Jeevay Rana Brothers (all contracts) and each contractor (own only)."""
from __future__ import annotations

import io
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from app.models.contract import Contract
from app.models.payment import PartyType
from app.models.trip import ReachingStatus, Trip, TripStatus
from app.services.calculation_service import settlement_status
from app.utils.excel_safety import neutralize_formulas
from app.services.excel_service import (
    CURRENCY_FORMAT, HEADER_FILL, HEADER_FONT, THIN_BORDER, TOTAL_FILL, TOTAL_FONT, _apply_header,
)

_DELIVERED = {TripStatus.REACHED, TripStatus.MEASUREMENT_VERIFIED, TripStatus.PAYMENT_PENDING,
              TripStatus.PAID, TripStatus.COMPLETED}


def _d(v) -> Decimal:
    return Decimal(str(v or 0))


def live_trips(contract: Contract) -> list[Trip]:
    return [t for t in contract.trips if t.deleted_at is None and t.trip_status != TripStatus.CANCELLED]


def trip_delivered(t: Trip) -> bool:
    return t.trip_status in _DELIVERED or t.reaching_status in {ReachingStatus.REACHED, ReachingStatus.VERIFIED}


def contractor_received(t: Trip) -> Decimal:
    return sum((_d(p.paid_amount) for p in t.payments
                if p.deleted_at is None and p.party_type == PartyType.CONTRACTOR), Decimal("0"))


def ledger(contract: Contract) -> dict:
    fare = _d(contract.fare_per_trip) if contract.fare_per_trip is not None else None
    trips = live_trips(contract)
    delivered = [t for t in trips if trip_delivered(t)]
    due = (fare * len(delivered)) if fare is not None else Decimal("0")
    received = sum((contractor_received(t) for t in trips), Decimal("0"))
    deal_value = fare * contract.required_dumpers if fare is not None and contract.required_dumpers else None
    return {
        "deal_value": float(deal_value) if deal_value is not None else None,
        "delivered_trips": len(delivered),
        "amount_due": float(due),
        "amount_received": float(received),
        "outstanding": float(max(due - received, Decimal("0"))),
        "contractor_payment_status": settlement_status(due, received),
        "contractor_paid_confirmed_at": contract.contractor_paid_confirmed_at,
        "admin_received_confirmed_at": contract.admin_received_confirmed_at,
    }


def _fmt_dt(v: Optional[datetime]) -> str:
    return v.strftime("%d-%b-%Y") if v else ""


def _sheet(wb: Workbook, title: str, heading: str, headers: list[str], rows: list[list], money_cols: set[int],
           total_cols: set[int] = frozenset()) -> None:
    ws = wb.create_sheet(title)
    _apply_header(ws, heading, len(headers))
    for i, h in enumerate(headers, start=1):
        c = ws.cell(row=5, column=i, value=h)
        c.fill, c.font, c.border = HEADER_FILL, HEADER_FONT, THIN_BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[5].height = 32
    for r, row in enumerate(rows, start=6):
        for i, v in enumerate(row, start=1):
            c = ws.cell(row=r, column=i, value=v)
            c.border = THIN_BORDER
            if i in money_cols and isinstance(v, (int, float)):
                c.number_format = CURRENCY_FORMAT
            if isinstance(v, date):
                c.number_format = "DD/MM/YYYY"
    if rows and total_cols:
        tr = len(rows) + 6
        ws.cell(row=tr, column=1, value="TOTAL")
        for i in range(1, len(headers) + 1):
            c = ws.cell(row=tr, column=i)
            c.fill, c.font, c.border = TOTAL_FILL, TOTAL_FONT, THIN_BORDER
            if i in total_cols:
                c.value = sum((row[i - 1] or 0) for row in rows if isinstance(row[i - 1], (int, float)))
                c.number_format = CURRENCY_FORMAT
    for i, h in enumerate(headers, start=1):
        width = max([len(str(h))] + [len(str(row[i - 1])) for row in rows if row[i - 1] is not None])
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 45)
    ws.freeze_panes = "A6"


def build_contracts_workbook(contracts: list[Contract]) -> io.BytesIO:
    wb = Workbook()
    wb.remove(wb.active)
    headers = [
        "Contract #", "Date", "Project", "Contractor", "Material", "Quantity", "From", "To",
        "Status", "Fare per dumper", "Dumpers agreed", "Deal value", "Trips delivered",
        "Amount due", "Received", "Outstanding", "Payment status",
        "Contractor: paid ✓", "HDMC: received ✓",
    ]
    rows, trip_rows = [], []
    for c in contracts:
        lg = ledger(c)
        rows.append([
            c.contract_number, c.created_at.date() if c.created_at else None, c.project_name,
            c.contractor.name if c.contractor else None, c.material.name if c.material else None,
            f"{float(c.quantity):,.2f} {c.quantity_unit or ''}".strip() if c.quantity is not None else "",
            c.loading_point, c.destination, c.status.value.replace("_", " ").title(),
            float(c.fare_per_trip) if c.fare_per_trip is not None else None, c.required_dumpers,
            lg["deal_value"], lg["delivered_trips"], lg["amount_due"], lg["amount_received"], lg["outstanding"],
            lg["contractor_payment_status"].title(),
            ("Yes · " + _fmt_dt(c.contractor_paid_confirmed_at)) if c.contractor_paid_confirmed_at else "No",
            ("Yes · " + _fmt_dt(c.admin_received_confirmed_at)) if c.admin_received_confirmed_at else "No",
        ])
        fare = float(c.fare_per_trip) if c.fare_per_trip is not None else None
        for t in sorted(live_trips(c), key=lambda t: (t.trip_date, t.trip_number)):
            got = float(contractor_received(t))
            delivered = trip_delivered(t)
            trip_rows.append([
                c.contract_number, t.trip_number, t.trip_date,
                t.dumper.vehicle_number if t.dumper else None,
                t.trip_status.value.replace("_", " ").title(),
                "Yes" if t.reaching_status == ReachingStatus.VERIFIED else ("Reached" if delivered else "No"),
                fare if delivered else None, got,
                max((fare or 0) - got, 0) if delivered else None,
            ])
    _sheet(wb, "Contracts", "Contractor ↔ Jeevay Rana Brothers deals", headers, rows,
           money_cols={10, 12, 14, 15, 16}, total_cols={14, 15, 16})
    _sheet(wb, "Trips", "Trips under each contract",
           ["Contract #", "Trip #", "Date", "Vehicle", "Trip status", "Delivery confirmed",
            "Fare due", "Received", "Outstanding"],
           trip_rows, money_cols={7, 8, 9}, total_cols={7, 8, 9})
    buf = io.BytesIO()
    neutralize_formulas(wb)
    wb.save(buf)
    buf.seek(0)
    return buf
