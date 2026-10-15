"""Cross-tenant authorization tests."""
from datetime import date

from app.models.trip import Trip, TripStatus
from app.models.payment import Payment, PartyType
from app.models.royalty import Royalty
from app.models.fuel import FuelRecord
from app.models.reaching import Reaching
from app.models.measurement import Measurement
from tests.conftest import login


def test_contractor_cannot_see_other_contractor_trip(client, contractor_users, db):
    u1, u2, c1, c2 = contractor_users

    trip = Trip(
        trip_number="TRP-2026-000001",
        trip_date=date.today(),
        contractor_id=c2.id,
        trip_status=TripStatus.DRAFT,
    )
    db.add(trip)
    db.commit()

    token = login(client, u1.email)
    resp = client.get(f"/api/v1/trips/{trip.id}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404


def _adda_two_trip(db, a2) -> Trip:
    trip = Trip(
        trip_number="TRP-2026-000002",
        trip_date=date.today(),
        adda_id=a2.id,
        gross_fare=20000,
        trip_status=TripStatus.DRAFT,
    )
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return trip


def test_adda_manager_cannot_update_other_addas_payment(client, adda_manager_users, db):
    u1, u2, a1, a2 = adda_manager_users
    trip = _adda_two_trip(db, a2)
    payment = Payment(
        trip_id=trip.id, party_type=PartyType.DUMPER_OWNER,
        gross_amount=1000, net_amount=1000, paid_amount=0, remaining_amount=1000,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    token = login(client, u1.email)  # manager of Adda One, trip belongs to Adda Two
    resp = client.patch(
        f"/api/v1/payments/{payment.id}",
        json={"paid_amount": 1000},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_adda_manager_cannot_update_other_addas_royalty(client, adda_manager_users, db):
    u1, u2, a1, a2 = adda_manager_users
    trip = _adda_two_trip(db, a2)
    royalty = Royalty(trip_id=trip.id, amount=42000)
    db.add(royalty)
    db.commit()
    db.refresh(royalty)

    token = login(client, u1.email)
    resp = client.patch(
        f"/api/v1/royalties/{royalty.id}",
        json={"amount": 50000, "paid_by": "ADDA_MANAGER"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_adda_manager_cannot_update_other_addas_fuel(client, adda_manager_users, db):
    u1, u2, a1, a2 = adda_manager_users
    trip = _adda_two_trip(db, a2)
    fuel = FuelRecord(trip_id=trip.id, fuel_amount=4000)
    db.add(fuel)
    db.commit()
    db.refresh(fuel)

    token = login(client, u1.email)
    resp = client.patch(
        f"/api/v1/fuel-records/{fuel.id}",
        json={"fuel_amount": 5000},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_adda_manager_cannot_update_other_addas_reaching(client, adda_manager_users, db):
    u1, u2, a1, a2 = adda_manager_users
    trip = _adda_two_trip(db, a2)
    reaching = Reaching(trip_id=trip.id)
    db.add(reaching)
    db.commit()
    db.refresh(reaching)

    token = login(client, u1.email)
    resp = client.patch(
        f"/api/v1/reachings/{reaching.id}",
        json={"status": "VERIFIED"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_adda_manager_cannot_verify_other_addas_measurement(client, adda_manager_users, db):
    u1, u2, a1, a2 = adda_manager_users
    trip = _adda_two_trip(db, a2)
    measurement = Measurement(
        trip_id=trip.id, gross_weight_kg=50000, tare_weight_kg=10000,
        net_weight_kg=40000, net_tons=40,
    )
    db.add(measurement)
    db.commit()
    db.refresh(measurement)

    token = login(client, u1.email)
    resp = client.post(
        f"/api/v1/measurements/{measurement.id}/verify",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


def test_dumper_owner_cannot_see_other_owners_trip(client, dumper_owner_users, db):
    u1, u2, o1, o2 = dumper_owner_users
    trip = Trip(
        trip_number="TRP-2026-000003",
        trip_date=date.today(),
        dumper_owner_id=o2.id,
        trip_status=TripStatus.DRAFT,
    )
    db.add(trip)
    db.commit()

    token = login(client, u1.email)
    resp = client.get(f"/api/v1/trips/{trip.id}", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 404
