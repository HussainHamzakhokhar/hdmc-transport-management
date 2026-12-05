"""
Excel report generation using openpyxl.

Produces professionally formatted .xlsx files with:
- Company header (Jeevay Rana Brothers)
- Column headers (frozen row)
- Auto-fit column widths
- Currency and number formatting
- Totals row
"""
import io
from datetime import date
from typing import Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app.models.trip import Trip, TripStatus, PaymentStatus
from app.models.user import User
from app.utils.excel_safety import neutralize_formulas

# ── Style constants ─────────────────────────────────────────────────────────────

HEADER_FILL = PatternFill("solid", fgColor="003366")   # dark blue
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
SUBHEADER_FILL = PatternFill("solid", fgColor="F28C28")  # orange accent
SUBHEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
TOTAL_FILL = PatternFill("solid", fgColor="DDEEFF")
TOTAL_FONT = Font(bold=True)
CURRENCY_FORMAT = '#,##0.00 "PKR"'
NUMBER_FORMAT = "#,##0.000"
DATE_FORMAT = "DD/MM/YYYY"

thin = Side(style="thin", color="CCCCCC")
THIN_BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)


def _apply_header(ws, text: str, num_cols: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=num_cols)
    cell = ws.cell(row=1, column=1, value="JEEVAY RANA BROTHERS STONE SUPPLIERS")
    cell.font = Font(bold=True, size=14, color="003366")
    cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=num_cols)
    ws.cell(row=2, column=1, value=text).font = Font(bold=True, size=12)
    ws.cell(row=2, column=1).alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=num_cols)
    ws.cell(row=3, column=1, value=f"Generated: {date.today().strftime('%d %B %Y')}").font = Font(size=9, italic=True)
    ws.cell(row=3, column=1).alignment = Alignment(horizontal="right")


def generate_trip_report_excel(
    db: Session,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    contractor_id: Optional[str] = None,
    adda_id: Optional[str] = None,
    trip_status: Optional[str] = None,
    payment_status: Optional[str] = None,
    report_type: str = "complete-financial",
    requesting_user: Optional[User] = None,
) -> io.BytesIO:
    """Generate a complete trip report as an Excel workbook. Always tenant-scoped
    when a requesting_user is supplied — callers that omit it get the unscoped
    (SUPER_ADMIN-only) legacy behavior, so every call site must pass it explicitly."""
    q = db.query(Trip)
    if requesting_user is not None:
        from app.core.scoping import apply_trip_scope
        q = apply_trip_scope(q, db, requesting_user=requesting_user)
    if date_from:
        q = q.filter(Trip.trip_date >= date_from)
    if date_to:
        q = q.filter(Trip.trip_date <= date_to)
    if contractor_id:
        q = q.filter(Trip.contractor_id == contractor_id)
    if adda_id:
        q = q.filter(Trip.adda_id == adda_id)
    if trip_status:
        q = q.filter(Trip.trip_status == trip_status)
    if payment_status:
        q = q.filter(Trip.payment_status == payment_status)
    elif report_type == "outstanding-payments":
        q = q.filter(Trip.payment_status != PaymentStatus.PAID)

    trips = q.order_by(Trip.trip_date.desc()).all()
    # Contractor identity is private to Jeevay Rana Brothers (and the contractor).
    show_contractor = requesting_user is None or requesting_user.role.value == "SUPER_ADMIN"

    title_map = {
        "daily-trips": "Daily Trips Report",
        "monthly-trips": "Monthly Trips Report",
        "contractor": "Contractor Report",
        "adda": "Adda Report",
        "dumper-owner-statement": "Dumper Owner Statement",
        "dumper-performance": "Dumper Performance Report",
        "royalty": "Royalty Report",
        "fuel": "Fuel Report",
        "commission": "Commission Report",
        "payment": "Payment Report",
        "outstanding-payments": "Outstanding Payments Report",
        "material-wise": "Material-wise Report",
        "project-wise": "Project-wise Report",
        "complete-financial": "Complete Financial Report",
    }

    wb = Workbook()
    ws = wb.active
    ws.title = "Trip Report"

    columns = [
        ("Trip #", 16),
        ("Builty #", 12),
        ("Date", 12),
        ("Contractor", 20),
        ("Adda", 16),
        ("Vehicle", 14),
        ("Driver", 18),
        ("Material", 14),
        ("From", 18),
        ("To", 18),
        ("Gross Wt (kg)", 14),
        ("Tare Wt (kg)", 14),
        ("Net Wt (kg)", 14),
        ("Net Tons", 10),
        ("Gross Fare (PKR)", 16),
        ("Commission (PKR)", 16),
        ("Fuel (PKR)", 14),
        ("Net Payment (PKR)", 16),
        ("Royalty (PKR)", 14),
        ("Royalty By", 14),
        ("Royalty Status", 14),
        ("Trip Status", 14),
        ("Payment Status", 14),
        ("Notes", 24),
    ]
    num_cols = len(columns)

    _apply_header(ws, title_map.get(report_type, "Complete Trip Report"), num_cols)

    # Column headers at row 5
    header_row = 5
    for col_idx, (col_name, col_width) in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=col_name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = col_width

    ws.row_dimensions[header_row].height = 30
    ws.freeze_panes = f"A{header_row + 1}"

    # Data rows
    totals = {
        "gross_fare": 0.0, "commission": 0.0,
        "fuel": 0.0, "net_payment": 0.0, "royalty": 0.0,
    }

    for row_idx, trip in enumerate(trips, start=header_row + 1):
        row_data = [
            trip.trip_number,
            trip.builty_number or "",
            trip.trip_date,
            (trip.contractor.name if trip.contractor else "") if show_contractor else "",
            trip.adda.name if trip.adda else "",
            trip.dumper.vehicle_number if trip.dumper else "",
            trip.driver.name if trip.driver else "",
            trip.material.name if trip.material else "",
            trip.loading_point or "",
            trip.destination or "",
            float(trip.gross_weight_kg) if trip.gross_weight_kg else None,
            float(trip.tare_weight_kg) if trip.tare_weight_kg else None,
            float(trip.net_weight_kg) if trip.net_weight_kg else None,
            float(trip.net_tons) if trip.net_tons else None,
            float(trip.gross_fare) if trip.gross_fare else None,
            float(trip.commission_amount) if trip.commission_amount else None,
            float(trip.fuel_amount) if trip.fuel_amount else None,
            float(trip.net_dumper_payment) if trip.net_dumper_payment else None,
            float(trip.royalty_amount) if trip.royalty_amount else None,
            trip.royalty_paid_by.value if trip.royalty_paid_by else "",
            trip.royalty_status.value,
            trip.trip_status.value,
            trip.payment_status.value,
            trip.notes or "",
        ]

        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center")

            # Formatting
            col_name = columns[col_idx - 1][0]
            if "PKR" in col_name and value is not None:
                cell.number_format = CURRENCY_FORMAT
            elif "kg" in col_name or "Tons" in col_name:
                if value is not None:
                    cell.number_format = NUMBER_FORMAT
            elif col_idx == 3 and isinstance(value, date):  # Date column
                cell.number_format = DATE_FORMAT

        # Running totals
        if trip.gross_fare:
            totals["gross_fare"] += float(trip.gross_fare)
        if trip.commission_amount:
            totals["commission"] += float(trip.commission_amount)
        if trip.fuel_amount:
            totals["fuel"] += float(trip.fuel_amount)
        if trip.net_dumper_payment:
            totals["net_payment"] += float(trip.net_dumper_payment)
        if trip.royalty_amount:
            totals["royalty"] += float(trip.royalty_amount)

    # Totals row
    if trips:
        total_row = header_row + len(trips) + 1
        ws.cell(row=total_row, column=1, value="TOTAL").font = TOTAL_FONT
        ws.cell(row=total_row, column=1).fill = TOTAL_FILL

        total_col_map = {15: totals["gross_fare"], 16: totals["commission"],
                        17: totals["fuel"], 18: totals["net_payment"], 19: totals["royalty"]}
        for col, val in total_col_map.items():
            cell = ws.cell(row=total_row, column=col, value=val)
            cell.number_format = CURRENCY_FORMAT
            cell.font = TOTAL_FONT
            cell.fill = TOTAL_FILL

    buffer = io.BytesIO()
    neutralize_formulas(wb)
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def generate_report_excel(
    db: Session,
    report_type: str,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    contractor_id: Optional[str] = None,
    adda_id: Optional[str] = None,
    trip_status: Optional[str] = None,
    requesting_user: Optional[User] = None,
) -> io.BytesIO:
    """Route Excel generation by report type."""
    return generate_trip_report_excel(
        db,
        date_from=date_from,
        date_to=date_to,
        contractor_id=contractor_id,
        adda_id=adda_id,
        trip_status=trip_status,
        report_type=report_type,
        requesting_user=requesting_user,
    )
