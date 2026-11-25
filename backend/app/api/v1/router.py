"""Central API v1 router — registers all sub-routers."""
from fastapi import APIRouter

from app.api.v1 import (
    auth, users, contractors, addas, adda_managers, dumper_owners,
    dumpers, drivers, materials, contracts, trips,
    measurements, payments, reports, dashboard,
    builty, royalty, fuel, commission, reaching,
    search, documents, audit_logs, settings, files, marketplace,
    offers, bills, notifications, fuel_stations, material_loadings, live, assistant,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(contractors.router)
api_router.include_router(addas.router)
api_router.include_router(adda_managers.router)
api_router.include_router(dumper_owners.router)
api_router.include_router(dumpers.router)
api_router.include_router(drivers.router)
api_router.include_router(materials.router)
api_router.include_router(contracts.router)
api_router.include_router(trips.router)
api_router.include_router(builty.router)
api_router.include_router(measurements.router)
api_router.include_router(royalty.router)
api_router.include_router(fuel.router)
api_router.include_router(commission.router)
api_router.include_router(reaching.router)
api_router.include_router(payments.router)
api_router.include_router(documents.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
api_router.include_router(search.router)
api_router.include_router(audit_logs.router)
api_router.include_router(settings.router)
api_router.include_router(files.router)
api_router.include_router(marketplace.router)
api_router.include_router(offers.router)
api_router.include_router(bills.router)
api_router.include_router(notifications.router)
api_router.include_router(fuel_stations.router)
api_router.include_router(material_loadings.router)
api_router.include_router(live.router)
api_router.include_router(assistant.router)
