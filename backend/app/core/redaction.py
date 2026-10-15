"""Role-based field redaction for trip payloads.

Scoping (app.core.scoping) decides *which* trips a user may see; this module
decides *which fields* of those trips they may see. Every trip response —
list, detail, dashboard, Excel export — goes through redact_trip().

- Contractor: no transporter identity, transporter fare, commission, fuel or
  dumper settlement — those are HDMC's internal dispatch details.
- Adda Manager / Dumper Owner: no Contractor identity.
- Driver / Fuel Provider / Material Provider: an allow-list of operational
  fields only — no money, no Contractor.
"""
from __future__ import annotations

from typing import Any, Dict

from app.models.user import UserRole

_CONTRACTOR_HIDDEN = {
    "adda_id", "adda_name", "adda_manager_id", "dumper_owner_id", "dumper_owner_name",
    "gross_fare", "commission_amount", "fuel_amount", "net_dumper_payment",
    "royalty_deducted", "material_deducted",
    "payment_status", "offer_id", "offer_recipient_id", "offer_number",
    "fuel_station_id", "fuel_station_name", "fuel_limit_liters", "dispatch_code",
    "fare_rate", "fare_rate_unit", "supplier_id", "supplier_name",
    "commissions", "fuel_records", "payments", "material_loadings", "audit_trail",
}

_TRANSPORTER_HIDDEN = {"contractor_id", "contractor_name", "contract_id"}

_OPERATIONAL_FIELDS = {
    "id", "trip_number", "trip_date", "builty_number", "dispatch_code",
    "vehicle_number", "driver_name", "dumper_id", "driver_id",
    "material_id", "material_name", "loading_point", "destination",
    "trip_status", "reaching_status", "notes",
    "builty", "documents", "reachings",
}

_ALLOWED_EXTRA = {
    UserRole.DRIVER: {
        "checks", "supplier_name", "fuel_station_name", "fuel_limit_liters",
        "measurements", "net_weight_kg", "net_tons",
        "gross_weight_kg", "tare_weight_kg", "royalty_paid_by", "royalty_status",
    },
    UserRole.FUEL_PROVIDER: {"fuel_station_id", "fuel_station_name", "fuel_limit_liters", "fuel_records"},
    UserRole.MATERIAL_PROVIDER: {
        "supplier_id", "supplier_name", "material_loadings", "royalties",
        "measurements", "net_weight_kg", "net_tons", "gross_weight_kg", "tare_weight_kg",
        "royalty_paid_by", "royalty_status",
    },
}

# Trip-list/aggregate fields that are lists of sub-records, and the
# sub-record fields a contractor may not see within otherwise-visible lists.
_CONTRACTOR_ROYALTY_FIELDS = {"id", "amount", "status", "paid_by", "receipt_number", "payment_date"}


def redact_trip(data: Dict[str, Any], role: UserRole) -> Dict[str, Any]:
    if role == UserRole.SUPER_ADMIN:
        return data
    if role == UserRole.CONTRACTOR:
        out = {k: v for k, v in data.items() if k not in _CONTRACTOR_HIDDEN}
        if isinstance(out.get("checks"), list):  # pump / source checks are HDMC-internal
            out["checks"] = [c for c in out["checks"] if c.get("key") in {"contract", "delivery"}]
        if isinstance(out.get("royalties"), list):
            out["royalties"] = [
                {k: v for k, v in r.items() if k in _CONTRACTOR_ROYALTY_FIELDS} for r in out["royalties"]
            ]
        return out
    if role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        return {k: v for k, v in data.items() if k not in _TRANSPORTER_HIDDEN}
    allowed = _OPERATIONAL_FIELDS | _ALLOWED_EXTRA.get(role, set())
    out = {k: v for k, v in data.items() if k in allowed}
    if role == UserRole.FUEL_PROVIDER and isinstance(out.get("fuel_records"), list):
        out["fuel_records"] = [
            {k: v for k, v in f.items() if k != "deduct_from_fare"} for f in out["fuel_records"]
        ]
    return out


# Document types each role may view on a trip it can see. None = all types.
_VISIBLE_DOC_TYPES = {
    UserRole.SUPER_ADMIN: None,
    UserRole.ADDA_MANAGER: None,
    UserRole.DUMPER_OWNER: None,
    UserRole.CONTRACTOR: {"BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "REACHING_RECEIPT", "MATERIAL_RECEIPT"},
    UserRole.DRIVER: {"BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "REACHING_RECEIPT", "FUEL_RECEIPT", "MATERIAL_RECEIPT"},
    UserRole.FUEL_PROVIDER: {"FUEL_RECEIPT"},
    UserRole.MATERIAL_PROVIDER: {"MATERIAL_RECEIPT", "ROYALTY_RECEIPT", "WEIGHBRIDGE"},
}

# Document types each role may upload on a trip it can see.
_UPLOADABLE_DOC_TYPES = {
    UserRole.SUPER_ADMIN: None,
    UserRole.ADDA_MANAGER: None,
    UserRole.DUMPER_OWNER: {"BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "FUEL_RECEIPT",
                            "REACHING_RECEIPT", "MATERIAL_RECEIPT", "OTHER"},
    UserRole.CONTRACTOR: {"ROYALTY_RECEIPT", "REACHING_RECEIPT"},
    UserRole.DRIVER: {"BUILTY", "WEIGHBRIDGE", "ROYALTY_RECEIPT", "REACHING_RECEIPT", "FUEL_RECEIPT", "MATERIAL_RECEIPT"},
    UserRole.FUEL_PROVIDER: {"FUEL_RECEIPT"},
    UserRole.MATERIAL_PROVIDER: {"MATERIAL_RECEIPT", "ROYALTY_RECEIPT", "WEIGHBRIDGE"},
}


def can_view_document_type(role: UserRole, document_type: str) -> bool:
    allowed = _VISIBLE_DOC_TYPES.get(role, set())
    return allowed is None or document_type in allowed


def can_upload_document_type(role: UserRole, document_type: str) -> bool:
    allowed = _UPLOADABLE_DOC_TYPES.get(role, set())
    return allowed is None or document_type in allowed
