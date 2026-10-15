"""Role-scoped database access."""
from app.repositories.base_repo import active_only, soft_delete_entity
from app.repositories.contractor_repo import (
    list_contractors,
    get_contractor_by_id,
    create_contractor,
    update_contractor,
    soft_delete_contractor,
)
from app.repositories.adda_repo import (
    list_addas,
    get_adda_by_id,
    create_adda,
    update_adda,
    soft_delete_adda,
)
from app.repositories.adda_manager_repo import (
    list_adda_managers,
    get_adda_manager_by_id,
    create_adda_manager,
    update_adda_manager,
    soft_delete_adda_manager,
)
from app.repositories.dumper_owner_repo import (
    list_dumper_owners,
    get_dumper_owner_by_id,
    create_dumper_owner,
    update_dumper_owner,
    soft_delete_dumper_owner,
)
from app.repositories.dumper_repo import (
    list_dumpers,
    get_dumper_by_id,
    create_dumper,
    update_dumper,
    soft_delete_dumper,
)
from app.repositories.driver_repo import (
    list_drivers,
    get_driver_by_id,
    create_driver,
    update_driver,
    soft_delete_driver,
)
from app.repositories.material_repo import (
    list_materials,
    get_material_by_id,
    create_material,
    update_material,
    soft_delete_material,
)
from app.repositories.supplier_repo import (
    list_suppliers,
    get_supplier_by_id,
    create_supplier,
    update_supplier,
    soft_delete_supplier,
)
from app.repositories.contract_repo import (
    list_contracts,
    get_contract_by_id,
    create_contract,
    update_contract,
    soft_delete_contract,
)
from app.repositories.payment_repo import list_payments, get_payment_by_id
from app.repositories.audit_repo import list_audit_logs
from app.repositories.trip_repo import list_trips, get_trip_by_id

__all__ = [
    "active_only",
    "soft_delete_entity",
    "list_contractors",
    "get_contractor_by_id",
    "create_contractor",
    "update_contractor",
    "soft_delete_contractor",
    "list_addas",
    "get_adda_by_id",
    "create_adda",
    "update_adda",
    "soft_delete_adda",
    "list_adda_managers",
    "get_adda_manager_by_id",
    "create_adda_manager",
    "update_adda_manager",
    "soft_delete_adda_manager",
    "list_dumper_owners",
    "get_dumper_owner_by_id",
    "create_dumper_owner",
    "update_dumper_owner",
    "soft_delete_dumper_owner",
    "list_dumpers",
    "get_dumper_by_id",
    "create_dumper",
    "update_dumper",
    "soft_delete_dumper",
    "list_drivers",
    "get_driver_by_id",
    "create_driver",
    "update_driver",
    "soft_delete_driver",
    "list_materials",
    "get_material_by_id",
    "create_material",
    "update_material",
    "soft_delete_material",
    "list_suppliers",
    "get_supplier_by_id",
    "create_supplier",
    "update_supplier",
    "soft_delete_supplier",
    "list_contracts",
    "get_contract_by_id",
    "create_contract",
    "update_contract",
    "soft_delete_contract",
    "list_payments",
    "get_payment_by_id",
    "list_audit_logs",
    "list_trips",
    "get_trip_by_id",
]
