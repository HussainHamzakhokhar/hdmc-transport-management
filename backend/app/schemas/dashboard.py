"""Dashboard summary schemas."""
from decimal import Decimal
from pydantic import BaseModel
from typing import List, Optional
from app.schemas.common import Money


class DashboardStats(BaseModel):
    # Counts
    total_contractors: int = 0
    total_addas: int = 0
    total_dumper_owners: int = 0
    total_dumpers: int = 0
    total_drivers: int = 0
    total_contracts: int = 0

    # Trip stats
    total_trips: int = 0
    trips_today: int = 0
    active_trips: int = 0     # ON_ROUTE + LOADING + LOADED + REACHED
    completed_trips: int = 0
    pending_trips: int = 0    # DRAFT + ASSIGNED
    cancelled_trips: int = 0
    payment_pending_trips: int = 0

    # Financial summaries (in PKR)
    total_gross_fare: Money = Decimal("0")
    total_commission: Money = Decimal("0")
    total_fuel: Money = Decimal("0")
    total_royalty: Money = Decimal("0")
    total_net_payments: Money = Decimal("0")
    pending_payments_amount: Money = Decimal("0")   # outstanding on bills in this user's view
    paid_amount: Money = Decimal("0")               # paid on bills in this user's view
    receivable_outstanding: Money = Decimal("0")    # contractors still owe HDMC (admin)

    # Platform / workflow (admin)
    total_material_providers: int = 0
    total_fuel_providers: int = 0
    pending_access_requests: int = 0
    new_contracts: int = 0               # SUBMITTED, not yet opened
    pending_contract_reviews: int = 0    # SUBMITTED + UNDER_REVIEW + CLARIFICATION_REQUESTED
    active_offers: int = 0               # OPEN + PARTIALLY_ALLOCATED
    accepted_offers: int = 0             # recipient accepted, awaiting HDMC confirmation
    unfilled_dumpers: int = 0            # required by approved contracts but not yet allocated
    unpaid_bills: int = 0

    # Transporter (Adda Manager / Dumper Owner)
    offers_received: int = 0
    offers_pending_response: int = 0
    offers_accepted: int = 0
    offers_declined: int = 0
    offers_confirmed: int = 0
    available_dumpers: int = 0
    busy_dumpers: int = 0

    # Contractor
    open_contracts: int = 0

    # Fuel provider (and admin consolidated fuel)
    fuel_transactions: int = 0
    fuel_liters: Money = Decimal("0")
    fuel_amount: Money = Decimal("0")

    # Material provider
    material_loadings: int = 0
    material_amount: Money = Decimal("0")


class RecentTripItem(BaseModel):
    id: str
    trip_number: str
    builty_number: Optional[str] = None
    trip_date: str
    vehicle_number: Optional[str] = None
    material_name: Optional[str] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    trip_status: str
    gross_fare: Optional[Money] = None
    net_dumper_payment: Optional[Money] = None


class DashboardResponse(BaseModel):
    role: Optional[str] = None
    stats: DashboardStats
    recent_trips: List[RecentTripItem] = []
