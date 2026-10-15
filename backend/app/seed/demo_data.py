"""
Demo / seed data for HDMC development environment.

Run via: python -m app.seed.demo_data

Creates realistic Pakistani business data:
- 1 super admin user
- 3 contractors
- 2 addas
- 5 dumper owners
- 10 dumpers
- 4 materials (including Boulder with Rs. 42,000 royalty per dumper)
- 2 suppliers
- 3 contracts
- 10 trips with varied statuses
"""
import sys
import os

# Allow running as a script
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))

from datetime import date, timedelta
import uuid
import random

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.auth.password import hash_password
from app.models import (
    Base, User, UserRole,
    Contractor, Adda, AddaManager, DumperOwner, Dumper, Driver,
    Material, RoyaltyType, MaterialSupplier, SupplierType,
    Contract, ContractStatus,
    Trip, TripStatus, RoyaltyPaidBy, RoyaltyStatus, ReachingStatus, PaymentStatus,
    Payment, PartyType, PaymentMethod,
)
from app.database import engine


def seed(db: Session) -> None:
    # ── Super Admin ────────────────────────────────────────────────────────────
    if not db.query(User).filter(User.email == "admin@hdmc.pk").first():
        admin = User(
            email="admin@hdmc.pk",
            password_hash=hash_password("Admin@1234"),
            full_name="HDMC Administrator",
            phone="0300-1234567",
            role=UserRole.SUPER_ADMIN,
        )
        db.add(admin)
        db.flush()
        print("✓ Super Admin created: admin@hdmc.pk / Admin@1234")
    else:
        print("  Super Admin already exists, skipping.")
        return  # Avoid duplicate seed

    # ── Materials ──────────────────────────────────────────────────────────────
    materials_data = [
        {"name": "Stone Boulder", "royalty_type": RoyaltyType.PER_DUMPER, "royalty_rate": 42000, "unit": "tons"},
        {"name": "Sand",          "royalty_type": RoyaltyType.PER_TON,    "royalty_rate": 150,   "unit": "tons"},
        {"name": "Crush",         "royalty_type": RoyaltyType.PER_TON,    "royalty_rate": 200,   "unit": "tons"},
        {"name": "Soil",          "royalty_type": RoyaltyType.NONE,       "royalty_rate": None,  "unit": "tons"},
    ]
    materials = {}
    for m_data in materials_data:
        mat = Material(**m_data)
        db.add(mat)
        db.flush()
        materials[mat.name] = mat
    print(f"✓ {len(materials)} materials created")

    # ── Material Suppliers ─────────────────────────────────────────────────────
    suppliers_data = [
        {
            "name": "Sargodha Boulder Quarry",
            "supplier_type": SupplierType.BOULDER_SUPPLIER,
            "contact_person": "Haji Zulfiqar",
            "phone": "0311-5550101",
            "location": "Sargodha, Punjab",
        },
        {
            "name": "Chenab Crush Plant",
            "supplier_type": SupplierType.CRUSH_PLANT,
            "contact_person": "Muhammad Akram",
            "phone": "0333-9870011",
            "location": "Chiniot, Punjab",
        },
    ]
    suppliers = []
    for s_data in suppliers_data:
        sup = MaterialSupplier(**s_data)
        db.add(sup)
        db.flush()
        suppliers.append(sup)
    print(f"✓ {len(suppliers)} suppliers created")

    # ── Contractors ────────────────────────────────────────────────────────────
    contractors_data = [
        {
            "name": "Park View Construction Company",
            "contact_person": "Imran Malik",
            "phone": "0321-4440001",
            "email": "imran@parkviewcc.pk",
            "address": "Lahore, Punjab",
        },
        {
            "name": "Bahria Town Developers",
            "contact_person": "Sajid Hussain",
            "phone": "0300-9990002",
            "email": "sajid@bahria.pk",
            "address": "Rawalpindi, Punjab",
        },
        {
            "name": "DHA Islamabad Projects",
            "contact_person": "Brigadier (R) Tariq",
            "phone": "051-9990003",
            "address": "Islamabad",
        },
    ]
    contractors = []
    for c_data in contractors_data:
        c = Contractor(**c_data)
        db.add(c)
        db.flush()
        contractors.append(c)

    # Contractor user accounts
    for i, contractor in enumerate(contractors):
        email = f"contractor{i+1}@hdmc.pk"
        user = User(
            email=email,
            password_hash=hash_password("Test@1234"),
            full_name=contractor.contact_person or contractor.name,
            role=UserRole.CONTRACTOR,
        )
        db.add(user)
        db.flush()
        contractor.user_id = user.id
    print(f"✓ {len(contractors)} contractors created")

    # ── Addas ──────────────────────────────────────────────────────────────────
    addas_data = [
        {
            "name": "Lahore Central Adda",
            "location": "Lahore Ring Road, Lahore",
            "contact_person": "Ustad Nawaz",
            "phone": "0321-7770001",
        },
        {
            "name": "Rawalpindi North Adda",
            "location": "G.T Road, Rawalpindi",
            "contact_person": "Ustad Rashid",
            "phone": "0333-8880002",
        },
    ]
    addas = []
    managers = []
    for i, a_data in enumerate(addas_data):
        adda = Adda(**a_data)
        db.add(adda)
        db.flush()
        addas.append(adda)

        # Create manager user account
        email = f"manager{i+1}@hdmc.pk"
        mgr_user = User(
            email=email,
            password_hash=hash_password("Test@1234"),
            full_name=a_data["contact_person"],
            phone=a_data["phone"],
            role=UserRole.ADDA_MANAGER,
        )
        db.add(mgr_user)
        db.flush()

        manager = AddaManager(
            adda_id=adda.id,
            user_id=mgr_user.id,
            name=a_data["contact_person"],
            phone=a_data["phone"],
            is_primary=True,
        )
        db.add(manager)
        db.flush()
        managers.append(manager)
    print(f"✓ {len(addas)} addas + {len(managers)} managers created")

    # ── Dumper Owners ──────────────────────────────────────────────────────────
    owners_data = [
        {"name": "Muhammad Iqbal Transport",   "phone": "0300-1110001", "cnic": "35201-1234567-1"},
        {"name": "Ghulam Mustafa & Sons",       "phone": "0311-2220002", "cnic": "35201-2345678-2"},
        {"name": "Ch. Aslam Dumpers",           "phone": "0321-3330003", "cnic": "35201-3456789-3"},
        {"name": "Haji Bashir Trucks",          "phone": "0333-4440004", "cnic": "35201-4567890-4"},
        {"name": "Al-Raheem Heavy Transport",   "phone": "0345-5550005", "cnic": "35201-5678901-5"},
    ]
    owners = []
    for i, o_data in enumerate(owners_data):
        owner = DumperOwner(**o_data)
        db.add(owner)
        db.flush()
        owners.append(owner)

        # User accounts for first 3 owners
        if i < 3:
            email = f"owner{i+1}@hdmc.pk"
            o_user = User(
                email=email,
                password_hash=hash_password("Test@1234"),
                full_name=owner.name,
                phone=owner.phone,
                role=UserRole.DUMPER_OWNER,
            )
            db.add(o_user)
            db.flush()
            owner.user_id = o_user.id
    print(f"✓ {len(owners)} dumper owners created")

    # ── Drivers ────────────────────────────────────────────────────────────────
    drivers_data = [
        {"name": "Ali Hassan",       "phone": "0300-6660001", "license_number": "LHR-2021-001"},
        {"name": "Basharat Ahmad",   "phone": "0311-7770002", "license_number": "LHR-2020-002"},
        {"name": "Zafar Iqbal",      "phone": "0321-8880003", "license_number": "RWP-2022-003"},
    ]
    drivers = []
    for i, d_data in enumerate(drivers_data):
        driver = Driver(owner_id=owners[i].id, **d_data)
        db.add(driver)
        db.flush()
        drivers.append(driver)
    print(f"✓ {len(drivers)} drivers created")

    # ── Dumpers ────────────────────────────────────────────────────────────────
    dumpers_raw = [
        ("611 TAA", owners[0], drivers[0], addas[0]),
        ("BAS-325", owners[0], None,       addas[0]),
        ("LEK-977", owners[1], drivers[1], addas[0]),
        ("ABT-662", owners[1], None,       addas[1]),
        ("RZK-811", owners[2], drivers[2], addas[1]),
        ("TAA-500", owners[2], None,       addas[1]),
        ("DUM-710", owners[3], None,       addas[0]),
        ("PKV-190", owners[3], None,       addas[0]),
        ("SGL-430", owners[4], None,       addas[1]),
        ("CHN-765", owners[4], None,       addas[1]),
    ]
    dumpers = []
    for vno, owner, driver, adda in dumpers_raw:
        d = Dumper(
            vehicle_number=vno,
            owner_id=owner.id,
            driver_id=driver.id if driver else None,
            adda_id=adda.id,
            capacity_tons=44.0,
            vehicle_type="Dumper Truck",
            model="Hino 700",
        )
        db.add(d)
        db.flush()
        dumpers.append(d)
    print(f"✓ {len(dumpers)} dumpers created")

    # ── Contracts ─────────────────────────────────────────────────────────────
    contracts_data = [
        {
            "contract_number": "HDMC-C-00001",
            "contractor_id": contractors[0].id,
            "adda_id": addas[0].id,
            "project_name": "Park View City Phase 5 – Road Works",
            "material_id": materials["Stone Boulder"].id,
            "supplier_id": suppliers[0].id,
            "destination": "Park View City, Islamabad",
            "required_dumpers": 5,
            "fare_per_trip": 20000,
            "start_date": date.today() - timedelta(days=30),
            "end_date": date.today() + timedelta(days=60),
            "status": ContractStatus.ACTIVE,
        },
        {
            "contract_number": "HDMC-C-00002",
            "contractor_id": contractors[1].id,
            "adda_id": addas[0].id,
            "project_name": "Bahria Town E-11 Foundation",
            "material_id": materials["Sand"].id,
            "supplier_id": suppliers[1].id,
            "destination": "E-11, Islamabad",
            "required_dumpers": 3,
            "fare_per_trip": 15000,
            "start_date": date.today() - timedelta(days=10),
            "end_date": date.today() + timedelta(days=90),
            "status": ContractStatus.ACTIVE,
        },
        {
            "contract_number": "HDMC-C-00003",
            "contractor_id": contractors[2].id,
            "adda_id": addas[1].id,
            "project_name": "DHA Phase 2 Extension",
            "material_id": materials["Crush"].id,
            "supplier_id": suppliers[1].id,
            "destination": "DHA Phase 2, Islamabad",
            "required_dumpers": 4,
            "fare_per_trip": 18000,
            "start_date": date.today() - timedelta(days=5),
            "end_date": date.today() + timedelta(days=120),
            "status": ContractStatus.ACTIVE,
        },
    ]
    contracts = []
    for c_data in contracts_data:
        c = Contract(**c_data)
        db.add(c)
        db.flush()
        contracts.append(c)
    print(f"✓ {len(contracts)} contracts created")

    # ── Trips ──────────────────────────────────────────────────────────────────
    boulder_mat = materials["Stone Boulder"]
    sand_mat = materials["Sand"]
    crush_mat = materials["Crush"]

    trips_raw = [
        # (builty, date_offset, contractor, contract, adda, mgr, owner, dumper, driver, material, supplier, loading, dest, gw, tw, fare, commission, fuel, royalty, royalty_by, status)
        ("852", -5, contractors[0], contracts[0], addas[0], managers[0], owners[0], dumpers[0], drivers[0], boulder_mat, suppliers[0],
         "Sargodha Quarry", "Park View City, Islamabad",
         57610, 13505, 20000, 1000, 4000, 42000, RoyaltyPaidBy.ADDA_MANAGER, TripStatus.COMPLETED),

        ("853", -4, contractors[0], contracts[0], addas[0], managers[0], owners[0], dumpers[1], None, boulder_mat, suppliers[0],
         "Sargodha Quarry", "Park View City, Islamabad",
         55200, 13000, 20000, 1000, 3500, 42000, RoyaltyPaidBy.ADDA_MANAGER, TripStatus.PAID),

        ("854", -3, contractors[0], contracts[0], addas[0], managers[0], owners[1], dumpers[2], drivers[1], boulder_mat, suppliers[0],
         "Sargodha Quarry", "Park View City, Islamabad",
         58100, 13800, 20000, 2000, 4000, 42000, RoyaltyPaidBy.CONTRACTOR, TripStatus.PAYMENT_PENDING),

        ("855", -2, contractors[1], contracts[1], addas[0], managers[0], owners[1], dumpers[3], None, sand_mat, suppliers[1],
         "Chenab River, Chiniot", "E-11, Islamabad",
         52000, 12000, 15000, 1000, 3000, None, None, TripStatus.ON_ROUTE),

        ("856", -1, contractors[1], contracts[1], addas[0], managers[0], owners[2], dumpers[4], drivers[2], sand_mat, suppliers[1],
         "Chenab River, Chiniot", "E-11, Islamabad",
         51500, 11800, 15000, 1000, 3200, None, None, TripStatus.REACHED),

        ("857", 0, contractors[2], contracts[2], addas[1], managers[1], owners[2], dumpers[5], None, crush_mat, suppliers[1],
         "Crush Plant, Chiniot", "DHA Phase 2, Islamabad",
         49000, 12200, 18000, 1500, 3500, None, None, TripStatus.LOADING),

        ("858", 0, contractors[2], contracts[2], addas[1], managers[1], owners[3], dumpers[6], None, crush_mat, suppliers[1],
         "Crush Plant, Chiniot", "DHA Phase 2, Islamabad",
         None, None, 18000, 1500, 3500, None, None, TripStatus.ASSIGNED),

        ("859", 0, contractors[0], contracts[0], addas[0], managers[0], owners[3], dumpers[7], None, boulder_mat, suppliers[0],
         "Sargodha Quarry", "Park View City, Islamabad",
         None, None, 20000, 1000, 4000, 42000, RoyaltyPaidBy.ADDA_MANAGER, TripStatus.DRAFT),

        ("860", 0, contractors[1], contracts[1], addas[0], managers[0], owners[4], dumpers[8], None, sand_mat, suppliers[1],
         "Chenab River, Chiniot", "E-11, Islamabad",
         None, None, 15000, 1000, 3000, None, None, TripStatus.DRAFT),

        ("861", -6, contractors[0], contracts[0], addas[0], managers[0], owners[0], dumpers[0], drivers[0], boulder_mat, suppliers[0],
         "Sargodha Quarry", "Park View City, Islamabad",
         56800, 13200, 20000, 1000, 4000, 42000, RoyaltyPaidBy.ADDA_MANAGER, TripStatus.COMPLETED),
    ]

    trip_counter = 1
    for row in trips_raw:
        (bno, day_off, contractor, contract, adda, manager, owner, dumper, driver, mat, sup,
         loading, dest, gw, tw, fare, commission, fuel, royalty, royalty_by, t_status) = row

        net_w = (gw - tw) if (gw and tw) else None
        net_t = (net_w / 1000.0) if net_w else None
        net_pay = (fare - commission - fuel) if fare else None

        trip = Trip(
            trip_number=f"TRP-{date.today().year}-{trip_counter:06d}",
            builty_number=bno,
            trip_date=date.today() + timedelta(days=day_off),
            contractor_id=contractor.id,
            contract_id=contract.id,
            adda_id=adda.id,
            adda_manager_id=manager.id,
            dumper_owner_id=owner.id,
            dumper_id=dumper.id,
            driver_id=driver.id if driver else None,
            material_id=mat.id,
            supplier_id=sup.id,
            loading_point=loading,
            destination=dest,
            gross_weight_kg=gw,
            tare_weight_kg=tw,
            net_weight_kg=net_w,
            net_tons=net_t,
            gross_fare=fare,
            commission_amount=commission,
            fuel_amount=fuel,
            net_dumper_payment=net_pay,
            royalty_amount=royalty,
            royalty_paid_by=royalty_by,
            royalty_status=RoyaltyStatus.PAID if royalty and t_status in {TripStatus.COMPLETED, TripStatus.PAID} else RoyaltyStatus.PENDING,
            reaching_status=ReachingStatus.VERIFIED if t_status in {TripStatus.COMPLETED, TripStatus.PAID} else ReachingStatus.PENDING,
            payment_status=PaymentStatus.PAID if t_status == TripStatus.COMPLETED else (
                PaymentStatus.PARTIAL if t_status == TripStatus.PAID else PaymentStatus.PENDING
            ),
            trip_status=t_status,
            is_demo=True,
        )
        db.add(trip)
        db.flush()

        # Add payment for completed trips
        if t_status in {TripStatus.COMPLETED, TripStatus.PAID} and net_pay:
            payment = Payment(
                trip_id=trip.id,
                party_name=owner.name,
                party_type=PartyType.DUMPER_OWNER,
                party_id=owner.id,
                gross_amount=fare,
                deductions=commission + fuel,
                net_amount=net_pay,
                paid_amount=net_pay,
                remaining_amount=0,
                payment_date=date.today() + timedelta(days=day_off + 1),
                payment_method=PaymentMethod.BANK_TRANSFER,
                status=PaymentStatus.PAID,
            )
            db.add(payment)

        trip_counter += 1

    print(f"✓ {len(trips_raw)} trips created")

    db.commit()
    print("\n✅ Demo data seeded successfully!")
    print("\nLogin credentials:")
    print("  Super Admin:  admin@hdmc.pk     / Admin@1234")
    print("  Manager 1:    manager1@hdmc.pk  / Test@1234")
    print("  Manager 2:    manager2@hdmc.pk  / Test@1234")
    print("  Contractor 1: contractor1@hdmc.pk / Test@1234")
    print("  Owner 1:      owner1@hdmc.pk    / Test@1234")


if __name__ == "__main__":
    print("Seeding HDMC demo data...")
    db = SessionLocal()
    try:
        seed(db)
    except Exception as e:
        db.rollback()
        print(f"❌ Seed failed: {e}")
        raise
    finally:
        db.close()
