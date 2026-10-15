"""End-to-end business rules: private contract -> HDMC review -> offer ->
accept / decline -> allocation -> trips with dispatch codes -> fuel at the
pump -> settlement, plus visibility rules for every role."""
from __future__ import annotations

import io
import uuid
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from app.auth.password import hash_password
from app.models.adda import Adda, AddaManager
from app.models.contractor import Contractor
from app.models.driver import Driver
from app.models.dumper import Dumper
from app.models.dumper_owner import DumperOwner
from app.models.fuel_station import FuelStation
from app.models.material import Material, RoyaltyType
from app.models.material_supplier import MaterialSupplier
from app.models.trip import Trip
from app.models.user import User, UserRole
from tests.conftest import login


def _user(db, email, role, **kw):
    u = User(email=email, password_hash=hash_password("Pass@1234"), full_name=email.split("@")[0], role=role, **kw)
    db.add(u)
    db.flush()
    return u


def H(token):
    return {"Authorization": f"Bearer {token}"}


def _err(resp):
    body = resp.json()
    return body.get("error", {}).get("message") or body.get("detail")


@pytest.fixture
def world(db):
    """Admin, two contractors, one adda (manager + 5 dumpers of owner A),
    owner B (3 dumpers, 1 driver), owner C (not invited), a pump, a crush
    plant, a driver login, and a material with a per-dumper royalty."""
    admin = _user(db, "admin@t.pk", UserRole.SUPER_ADMIN)
    c1u = _user(db, "c1@t.pk", UserRole.CONTRACTOR)
    c2u = _user(db, "c2@t.pk", UserRole.CONTRACTOR)
    c1 = Contractor(name="Builder One", user_id=c1u.id)
    c2 = Contractor(name="Builder Two", user_id=c2u.id)
    db.add_all([c1, c2])

    adda = Adda(name="Sargodha Adda")
    db.add(adda)
    db.flush()
    amu = _user(db, "am@t.pk", UserRole.ADDA_MANAGER)
    db.add(AddaManager(adda_id=adda.id, user_id=amu.id, name="Adda Boss"))

    owner_a = DumperOwner(name="Owner A")
    obu = _user(db, "ob@t.pk", UserRole.DUMPER_OWNER)
    owner_b = DumperOwner(name="Owner B", user_id=obu.id)
    ocu = _user(db, "oc@t.pk", UserRole.DUMPER_OWNER)
    owner_c = DumperOwner(name="Owner C", user_id=ocu.id)
    db.add_all([owner_a, owner_b, owner_c])
    db.flush()

    adda_dumpers = [Dumper(vehicle_number=f"SGD-{i}", owner_id=owner_a.id, adda_id=adda.id) for i in range(5)]
    b_dumpers = [Dumper(vehicle_number=f"OBB-{i}", owner_id=owner_b.id) for i in range(3)]
    c_dumper = Dumper(vehicle_number="OCC-1", owner_id=owner_c.id)
    db.add_all(adda_dumpers + b_dumpers + [c_dumper])

    du = _user(db, "driver@t.pk", UserRole.DRIVER)
    driver_b = Driver(owner_id=owner_b.id, name="Driver B", user_id=du.id)
    db.add(driver_b)

    fpu = _user(db, "pump@t.pk", UserRole.FUEL_PROVIDER)
    pump = FuelStation(name="Kallar Pump", user_id=fpu.id)
    fp2u = _user(db, "pump2@t.pk", UserRole.FUEL_PROVIDER)
    pump2 = FuelStation(name="Other Pump", user_id=fp2u.id)
    mpu = _user(db, "plant@t.pk", UserRole.MATERIAL_PROVIDER)
    plant = MaterialSupplier(name="Sargodha Crush", user_id=mpu.id)
    boulder = Material(name="Stone Boulder", royalty_type=RoyaltyType.PER_DUMPER, royalty_rate=42000)
    db.add_all([pump, pump2, plant, boulder])
    db.commit()
    return dict(
        admin=admin, c1u=c1u, c2u=c2u, c1=c1, c2=c2, adda=adda, amu=amu, owner_a=owner_a, owner_b=owner_b,
        obu=obu, owner_c=owner_c, ocu=ocu, adda_dumpers=adda_dumpers, b_dumpers=b_dumpers, c_dumper=c_dumper,
        du=du, driver_b=driver_b, fpu=fpu, pump=pump, fp2u=fp2u, pump2=pump2, mpu=mpu, plant=plant, boulder=boulder,
    )


def _submit_contract(client, world, token=None, dumpers=10):
    token = token or login(client, "c1@t.pk")
    resp = client.post("/api/v1/contracts/request", headers=H(token), json={
        "project_name": "Islamabad Highway", "material_id": str(world["boulder"].id),
        "loading_point": "Sargodha", "destination": "Islamabad", "required_dumpers": dumpers,
        "royalty_payer": "HDMC",
    })
    assert resp.status_code == 201, resp.text
    return resp.json()


def _approved_contract(client, world, admin_token, fare=95000):
    contract = _submit_contract(client, world)
    r = client.post(f"/api/v1/contracts/{contract['id']}/review", headers=H(admin_token),
                    json={"action": "APPROVE", "fare_per_trip": fare, "admin_notes": "internal: margin 10k"})
    assert r.status_code == 200, r.text
    return r.json()


def _publish(client, world, admin_token, contract_id, *, required=10, owners=None, **extra):
    body = {
        "rate": 85000, "rate_unit": "PER_DUMPER", "required_dumpers": required,
        "adda_ids": [str(world["adda"].id)],
        "dumper_owner_ids": [str(o.id) for o in (owners if owners is not None else [world["owner_b"]])],
        "supplier_id": str(world["plant"].id), "fuel_station_id": str(world["pump"].id),
        "fuel_limit_liters": 120, "commission_type": "FIXED_AMOUNT", "commission_amount": 2000,
        "terms": "Load within 2 days",
    }
    body.update(extra)
    r = client.post(f"/api/v1/contracts/{contract_id}/offers", headers=H(admin_token), json=body)
    assert r.status_code == 201, r.text
    return r.json()


# ── Contract visibility ──────────────────────────────────────────────────────

def test_submitted_contract_visible_only_to_admin_and_its_contractor(client, world):
    contract = _submit_contract(client, world)
    assert contract["status"] == "SUBMITTED"
    assert contract["contractor_id"] == str(world["c1"].id)

    admin = login(client, "admin@t.pk")
    assert any(c["id"] == contract["id"] for c in client.get("/api/v1/contracts/", headers=H(admin)).json()["items"])

    for email in ("am@t.pk", "ob@t.pk", "c2@t.pk", "driver@t.pk", "pump@t.pk", "plant@t.pk"):
        tok = login(client, email)
        assert client.get(f"/api/v1/contracts/{contract['id']}", headers=H(tok)).status_code == 404, email
        listed = client.get("/api/v1/contracts/", headers=H(tok)).json()["items"]
        assert all(c["id"] != contract["id"] for c in listed), email


def test_contractor_cannot_spoof_owner_fare_or_status(client, world):
    tok = login(client, "c1@t.pk")
    # legacy endpoint: contractor_id from the body is ignored
    r = client.post("/api/v1/contracts/", headers=H(tok), json={
        "contractor_id": str(world["c2"].id), "project_name": "Road X", "destination": "Site Y",
        "required_dumpers": 2, "fare_per_trip": 1, "status": "APPROVED",
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["contractor_id"] == str(world["c1"].id)
    assert body["status"] == "SUBMITTED"
    assert body["fare_per_trip"] is None

    r = client.patch(f"/api/v1/contracts/{body['id']}", headers=H(tok), json={"fare_per_trip": 10})
    assert r.status_code == 403
    r = client.patch(f"/api/v1/contracts/{body['id']}", headers=H(tok), json={"status": "APPROVED"})
    assert r.status_code == 403


def test_review_flow_and_contractor_sees_quote_not_internal_notes(client, world):
    admin = login(client, "admin@t.pk")
    contract = _submit_contract(client, world)
    r = client.post(f"/api/v1/contracts/{contract['id']}/review", headers=H(admin), json={"action": "REJECT"})
    assert r.status_code == 400  # a reason is required
    r = client.post(f"/api/v1/contracts/{contract['id']}/review", headers=H(admin),
                    json={"action": "REQUEST_CLARIFICATION", "note": "Which site gate?"})
    assert r.json()["status"] == "CLARIFICATION_REQUESTED"

    ctok = login(client, "c1@t.pk")
    assert client.patch(f"/api/v1/contracts/{contract['id']}", headers=H(ctok),
                        json={"destination": "Islamabad Gate 3"}).status_code == 200
    assert client.post(f"/api/v1/contracts/{contract['id']}/submit", headers=H(ctok)).json()["status"] == "SUBMITTED"

    r = client.post(f"/api/v1/contracts/{contract['id']}/review", headers=H(admin),
                    json={"action": "APPROVE", "fare_per_trip": 95000, "admin_notes": "secret"})
    assert r.json()["status"] == "APPROVED"
    mine = client.get(f"/api/v1/contracts/{contract['id']}", headers=H(ctok)).json()
    assert mine["fare_per_trip"] == 95000
    assert mine["admin_notes"] is None

    notes = client.get("/api/v1/notifications", headers=H(ctok)).json()
    assert any("approved" in n["title"] for n in notes["items"])


# ── Offers ───────────────────────────────────────────────────────────────────

def test_offer_requires_approval_and_hides_contractor(client, world):
    admin = login(client, "admin@t.pk")
    contract = _submit_contract(client, world)
    r = client.post(f"/api/v1/contracts/{contract['id']}/offers", headers=H(admin),
                    json={"rate": 85000, "required_dumpers": 10, "adda_ids": [str(world["adda"].id)]})
    assert r.status_code == 400  # not approved yet

    client.post(f"/api/v1/contracts/{contract['id']}/review", headers=H(admin), json={"action": "APPROVE"})
    offer = _publish(client, world, admin, contract["id"])
    assert offer["status"] == "OPEN"
    assert client.get(f"/api/v1/contracts/{contract['id']}", headers=H(admin)).json()["status"] == "PUBLISHED"

    am = login(client, "am@t.pk")
    seen = client.get("/api/v1/offers", headers=H(am)).json()["items"]
    assert len(seen) == 1
    o = seen[0]
    for hidden in ("contract_id", "contract_number", "contractor_name", "contract_fare_per_trip", "recipients"):
        assert hidden not in o
    assert o["rate"] == 85000 and o["loading_point"] == "Sargodha" and o["destination"] == "Islamabad"
    assert o["my_response"]["status"] == "PENDING"

    # Owner C was not invited
    oc = login(client, "oc@t.pk")
    assert client.get("/api/v1/offers", headers=H(oc)).json()["items"] == []
    assert client.get(f"/api/v1/offers/{offer['id']}", headers=H(oc)).status_code == 404
    assert client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(oc),
                       json={"action": "ACCEPT", "dumpers_offered": 1}).status_code == 404
    # Contractor never sees offers
    assert client.get("/api/v1/offers", headers=H(login(client, "c1@t.pk"))).status_code == 404


def test_partial_allocation_across_recipients(client, world):
    admin = login(client, "admin@t.pk")
    contract = _approved_contract(client, world, admin)
    offer = _publish(client, world, admin, contract["id"])
    am, ob = login(client, "am@t.pk"), login(client, "ob@t.pk")

    r = client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(ob), json={"action": "ACCEPT", "dumpers_offered": 4})
    assert r.status_code == 400 and "only 3" in _err(r).lower()  # owner B has 3 dumpers
    assert client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(ob),
                       json={"action": "ACCEPT", "dumpers_offered": 3}).status_code == 200
    assert client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(am),
                       json={"action": "ACCEPT", "dumpers_offered": 4}).status_code == 200

    full = client.get(f"/api/v1/offers/{offer['id']}", headers=H(admin)).json()
    rec = {r["name"]: r for r in full["recipients"]}
    assert rec["Sargodha Adda"]["status"] == "ACCEPTED" and rec["Owner B"]["dumpers_offered"] == 3

    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/confirm",
                    headers=H(admin), json={"dumpers": 4})
    assert r.json()["status"] == "PARTIALLY_ALLOCATED" and r.json()["remaining_dumpers"] == 6
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Owner B']['id']}/confirm",
                    headers=H(admin), json={"dumpers": 3})
    assert r.json()["confirmed_dumpers"] == 7 and r.json()["remaining_dumpers"] == 3
    assert client.get(f"/api/v1/contracts/{contract['id']}", headers=H(admin)).json()["status"] == "ASSIGNED"

    # can't push the adda over the remaining requirement
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/confirm",
                    headers=H(admin), json={"dumpers": 8})
    assert r.status_code == 400
    # a non-admin can't confirm
    assert client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Owner B']['id']}/confirm",
                       headers=H(ob), json={"dumpers": 3}).status_code == 403
    # a confirmed recipient can't re-respond
    assert client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(ob),
                       json={"action": "DECLINE"}).status_code == 409


def _allocated(client, world, admin, *, required=10, adda=4, owner=3, **extra):
    contract = _approved_contract(client, world, admin)
    offer = _publish(client, world, admin, contract["id"], required=required, **extra)
    am, ob = login(client, "am@t.pk"), login(client, "ob@t.pk")
    client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(am), json={"action": "ACCEPT", "dumpers_offered": adda})
    client.post(f"/api/v1/offers/{offer['id']}/respond", headers=H(ob), json={"action": "ACCEPT", "dumpers_offered": owner})
    full = client.get(f"/api/v1/offers/{offer['id']}", headers=H(admin)).json()
    rec = {r["name"]: r for r in full["recipients"]}
    client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/confirm",
                headers=H(admin), json={"dumpers": adda})
    client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Owner B']['id']}/confirm",
                headers=H(admin), json={"dumpers": owner})
    return contract, offer, rec, am, ob


def test_assign_dumpers_creates_linked_trips_without_conflicts(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    adda_rid, owner_rid = rec["Sargodha Adda"]["id"], rec["Owner B"]["id"]
    d = world["adda_dumpers"]

    # someone else's dumper
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{adda_rid}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["b_dumpers"][0].id)}]})
    assert r.status_code == 403
    # the owner can't assign on the adda's allocation
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{adda_rid}/assign", headers=H(ob),
                    json={"assignments": [{"dumper_id": str(world["b_dumpers"][0].id)}]})
    assert r.status_code == 404

    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{adda_rid}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(d[0].id)}, {"dumper_id": str(d[1].id)}]})
    assert r.status_code == 200, r.text
    trips = r.json()["trips"]
    assert len(trips) == 2 and all(t["dispatch_code"].startswith("HD-") for t in trips)
    assert len({t["dispatch_code"] for t in trips}) == 2

    t = db.query(Trip).filter(Trip.trip_number == trips[0]["trip_number"]).first()
    assert t.contract_id is not None and str(t.offer_id) == offer["id"] and str(t.offer_recipient_id) == adda_rid
    assert t.contractor_id == world["c1"].id and t.adda_id == world["adda"].id
    assert t.dumper_owner_id == world["owner_a"].id and t.trip_status.value == "ASSIGNED"
    assert Decimal(str(t.gross_fare)) == Decimal("85000") and Decimal(str(t.commission_amount)) == Decimal("2000")
    assert Decimal(str(t.net_dumper_payment)) == Decimal("83000")
    assert t.royalty_paid_by.value == "HDMC" and t.fuel_station_id == world["pump"].id

    # same dumper again -> busy
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{adda_rid}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(d[0].id)}]})
    assert r.status_code == 409
    # beyond the confirmed 4
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{adda_rid}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(x.id)} for x in d[2:5]]})
    assert r.status_code == 400
    # a dumper on an active trip can't be put on a manual trip either
    r = client.post("/api/v1/trips/", headers=H(am), json={"trip_date": str(date.today()), "dumper_id": str(d[0].id)})
    assert r.status_code == 409

    # driver must work for the dumper's owner
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{owner_rid}/assign", headers=H(ob),
                    json={"assignments": [{"dumper_id": str(world["b_dumpers"][0].id), "driver_id": str(world["driver_b"].id)}]})
    assert r.status_code == 200, r.text

    # contract progress + notifications to the pump, the plant and the driver
    for email, link in (("pump@t.pk", "/fuel-station"), ("plant@t.pk", "/loadings"), ("driver@t.pk", "/trips/")):
        items = client.get("/api/v1/notifications", headers=H(login(client, email))).json()["items"]
        assert any(n["link"] and n["link"].startswith(link) for n in items), email


def test_role_redaction_on_trips(client, world):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Owner B']['id']}/assign", headers=H(ob),
                    json={"assignments": [{"dumper_id": str(world["b_dumpers"][0].id), "driver_id": str(world["driver_b"].id)}]})
    trip_id = r.json()["trips"][0]["id"]

    c = client.get(f"/api/v1/trips/{trip_id}", headers=H(login(client, "c1@t.pk"))).json()
    for hidden in ("gross_fare", "commission_amount", "net_dumper_payment", "adda_name", "dumper_owner_name",
                   "dispatch_code", "fuel_records", "payments", "commissions"):
        assert hidden not in c, hidden
    assert c["vehicle_number"] == "OBB-0"

    o = client.get(f"/api/v1/trips/{trip_id}", headers=H(ob)).json()
    assert "contractor_name" not in o and o["gross_fare"] == 85000

    drv = client.get(f"/api/v1/trips/{trip_id}", headers=H(login(client, "driver@t.pk"))).json()
    assert drv["dispatch_code"] and "gross_fare" not in drv and "contractor_name" not in drv
    assert client.get("/api/v1/trips/", headers=H(login(client, "driver@t.pk"))).json()["total"] == 1

    # Contractor 2 and Owner C see nothing
    assert client.get(f"/api/v1/trips/{trip_id}", headers=H(login(client, "c2@t.pk"))).status_code == 404
    assert client.get(f"/api/v1/trips/{trip_id}", headers=H(login(client, "oc@t.pk"))).status_code == 404
    # Contractors can no longer list drivers / dumpers / other contractors
    ctok = login(client, "c1@t.pk")
    assert client.get("/api/v1/drivers/", headers=H(ctok)).json()["total"] == 0
    assert client.get("/api/v1/dumpers/", headers=H(ctok)).json()["total"] == 0
    assert client.get("/api/v1/contractors/", headers=H(am)).json()["total"] == 0


# ── Fuel at the pump, settlement, bills ──────────────────────────────────────

def test_fuel_by_dispatch_code_and_settlement(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    trip = r.json()["trips"][0]
    code = trip["dispatch_code"]

    pump, pump2 = login(client, "pump@t.pk"), login(client, "pump2@t.pk")
    look = client.get(f"/api/v1/fuel-station/lookup?code={code}", headers=H(pump))
    assert look.status_code == 200 and look.json()["vehicle_number"] == "SGD-0"
    assert client.get(f"/api/v1/fuel-station/lookup?code={code}", headers=H(pump2)).status_code == 404

    r = client.post("/api/v1/fuel-station/transactions", headers=H(pump),
                    json={"dispatch_code": code, "fuel_liters": 150, "fuel_amount": 45000})
    assert r.status_code == 400  # over the 120 L authorised
    r = client.post("/api/v1/fuel-station/transactions", headers=H(pump),
                    json={"dispatch_code": code, "fuel_liters": 100, "fuel_amount": 30000, "receipt_number": "P-77"})
    assert r.status_code == 201, r.text
    fuel_id = r.json()["id"]

    t = db.query(Trip).filter(Trip.id == uuid.UUID(trip["id"])).first()
    db.refresh(t)
    # Net = 85,000 − 2,000 commission − 30,000 fuel
    assert Decimal(str(t.fuel_amount)) == Decimal("30000")
    assert Decimal(str(t.net_dumper_payment)) == Decimal("53000")

    # royalty from the material rule (Rs 42,000 per dumper): HDMC pays the source
    # and recovers it from the transporter's fare
    r = client.post(f"/api/v1/trips/{trip['id']}/royalty", headers=H(admin), json={"paid_by": "HDMC"})
    assert r.status_code == 201 and r.json()["amount"] == 42000 and r.json()["deduct_from_fare"] is True
    db.refresh(t)
    assert Decimal(str(t.royalty_deducted)) == Decimal("42000")
    assert Decimal(str(t.net_dumper_payment)) == Decimal("11000")

    # pump 2 can't see pump 1's records; contractor can't see fuel at all
    assert client.get("/api/v1/fuel-station/transactions", headers=H(pump2)).json()["total"] == 0
    assert client.get(f"/api/v1/trips/{trip['id']}/fuel", headers=H(login(client, "c1@t.pk"))).status_code == 404

    # Bills: admin sees settlement + fuel + royalty; each party only its own
    bills = client.get("/api/v1/bills", headers=H(admin)).json()
    types = {b["bill_type"] for b in bills["items"]}
    assert {"TRANSPORTER", "FUEL", "ROYALTY", "CONTRACTOR"} <= types
    settle = next(b for b in bills["items"] if b["bill_type"] == "TRANSPORTER" and b["trip_id"] == trip["id"])
    assert settle["amount"] == 11000 and settle["status"] == "PENDING"
    assert "royalty 42,000" in settle["description"] and settle["delivery_confirmed"] is False

    assert {b["bill_type"] for b in client.get("/api/v1/bills", headers=H(pump)).json()["items"]} == {"FUEL"}
    assert client.get("/api/v1/bills", headers=H(pump2)).json()["items"] == []
    assert {b["bill_type"] for b in client.get("/api/v1/bills", headers=H(am)).json()["items"]} == {"TRANSPORTER"}
    assert client.get("/api/v1/bills", headers=H(ob)).json()["items"] == []  # owner B has no trips here
    plant_bills = client.get("/api/v1/bills", headers=H(login(client, "plant@t.pk"))).json()["items"]
    assert {b["bill_type"] for b in plant_bills} == {"ROYALTY"}

    # tick marks
    assert client.post("/api/v1/bills/mark-paid", headers=H(am),
                       json={"bill_type": "FUEL", "ref_id": fuel_id}).status_code == 403
    assert client.post("/api/v1/bills/mark-paid", headers=H(admin),
                       json={"bill_type": "FUEL", "ref_id": fuel_id}).status_code == 200
    assert client.get("/api/v1/bills?bill_type=FUEL", headers=H(pump)).json()["items"][0]["status"] == "PAID"
    assert client.post("/api/v1/bills/mark-paid", headers=H(admin),
                       json={"bill_type": "FUEL", "ref_id": fuel_id, "paid": False}).status_code == 200
    assert client.get("/api/v1/bills?bill_type=FUEL", headers=H(pump)).json()["items"][0]["status"] == "PENDING"

    assert client.post("/api/v1/bills/mark-paid", headers=H(admin),
                       json={"bill_type": "TRANSPORTER", "ref_id": trip["id"], "reference_number": "CHQ-1"}).status_code == 200
    db.refresh(t)
    assert t.payment_status.value == "PAID"
    assert client.post("/api/v1/bills/mark-paid", headers=H(admin),
                       json={"bill_type": "TRANSPORTER", "ref_id": trip["id"]}).status_code == 400  # nothing left


def test_partial_payments_add_up(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    trip_id = r.json()["trips"][0]["id"]
    base = {"trip_id": trip_id, "party_type": "DUMPER_OWNER", "gross_amount": 85000, "deductions": 2000,
            "net_amount": 83000, "remaining_amount": 0}
    r1 = client.post(f"/api/v1/trips/{trip_id}/payments", headers=H(admin), json={**base, "paid_amount": 50000})
    assert r1.status_code == 201 and r1.json()["status"] == "PARTIAL" and r1.json()["remaining_amount"] == 33000
    r2 = client.post(f"/api/v1/trips/{trip_id}/payments", headers=H(admin), json={**base, "paid_amount": 40000})
    assert r2.status_code == 400  # overpayment
    r3 = client.post(f"/api/v1/trips/{trip_id}/payments", headers=H(admin), json={**base, "paid_amount": 33000})
    assert r3.json()["status"] == "PAID"
    assert db.query(Trip).filter(Trip.id == uuid.UUID(trip_id)).first().payment_status.value == "PAID"
    assert client.post(f"/api/v1/trips/{trip_id}/payments", headers=H(admin),
                       json={**base, "paid_amount": -5}).status_code == 400


def test_material_loading_and_receipt_permissions(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    trip = r.json()["trips"][0]
    plant = login(client, "plant@t.pk")
    r = client.post("/api/v1/material-loadings", headers=H(plant), json={
        "dispatch_code": trip["dispatch_code"], "quantity": 44.1, "quantity_unit": "tons", "amount": 20000,
        "receipt_number": "CR-1"})
    assert r.status_code == 201, r.text
    loading_id = r.json()["id"]

    pdf = ("receipt.pdf", io.BytesIO(b"%PDF-1.4 test"), "application/pdf")
    r = client.post(f"/api/v1/records/material-loading/{loading_id}/receipt", headers=H(plant), files={"file": pdf})
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]

    pump = login(client, "pump@t.pk")
    r = client.post(f"/api/v1/trips/{trip['id']}/documents", headers=H(pump),
                    files={"file": ("p.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
                    data={"document_type": "PAYMENT_RECEIPT"})
    assert r.status_code == 403
    # pump can't see the plant's receipt; adda manager can; contractor can (material receipt)
    assert client.get(f"/api/v1/documents/{doc_id}", headers=H(pump)).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}", headers=H(am)).status_code == 200
    assert client.get(f"/api/v1/documents/{doc_id}", headers=H(login(client, "c1@t.pk"))).status_code == 200
    assert client.get(f"/api/v1/documents/{doc_id}", headers=H(login(client, "c2@t.pk"))).status_code == 404
    # an adda manager's payment receipt is invisible to the contractor
    r = client.post(f"/api/v1/trips/{trip['id']}/documents", headers=H(am),
                    files={"file": ("pay.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")},
                    data={"document_type": "PAYMENT_RECEIPT"})
    assert r.status_code == 201
    ctok = login(client, "c1@t.pk")
    types = {d["document_type"] for d in client.get(f"/api/v1/trips/{trip['id']}/documents", headers=H(ctok)).json()}
    assert "PAYMENT_RECEIPT" not in types and "MATERIAL_RECEIPT" in types


# ── Access requests & Google ─────────────────────────────────────────────────

def test_access_request_approval_links_profile(client, world):
    r = client.post("/api/v1/auth/register", json={
        "full_name": "Pump Owner", "company_name": "Bhalwal Pump", "email": "newpump@t.pk",
        "password": "Pass@1234", "requested_role": "FUEL_PROVIDER", "details": "Bhalwal"})
    assert r.status_code == 201
    r = client.post("/api/v1/auth/login", data={"username": "newpump@t.pk", "password": "Pass@1234"})
    assert r.status_code == 403 and "approval" in _err(r)

    r = client.post("/api/v1/auth/register", json={
        "full_name": "Sneaky", "email": "sneak@t.pk", "password": "Pass@1234", "requested_role": "SUPER_ADMIN"})
    assert r.status_code == 400

    admin = login(client, "admin@t.pk")
    pending = client.get("/api/v1/users/?approval_status=PENDING", headers=H(admin)).json()["items"]
    req = next(u for u in pending if u["email"] == "newpump@t.pk")
    assert req["requested_role"] == "FUEL_PROVIDER"
    assert client.post(f"/api/v1/users/{req['id']}/approve", headers=H(login(client, "am@t.pk")),
                       json={"role": "SUPER_ADMIN"}).status_code == 403
    r = client.post(f"/api/v1/users/{req['id']}/approve", headers=H(admin),
                    json={"role": "FUEL_PROVIDER", "create_new": True})
    assert r.status_code == 200, r.text
    assert r.json()["profile"]["type"] == "FUEL_STATION" and r.json()["profile"]["name"] == "Bhalwal Pump"
    tok = login(client, "newpump@t.pk")
    me = client.get("/api/v1/auth/me", headers=H(tok)).json()
    assert me["role"] == "FUEL_PROVIDER" and me["profile"]["name"] == "Bhalwal Pump"

    # the last admin can't be demoted / deactivated
    assert client.patch(f"/api/v1/users/{world['admin'].id}", headers=H(admin), json={"is_active": False}).status_code == 400


def test_google_sign_in_never_grants_a_role(client, world, monkeypatch):
    from app.api.v1 import auth as auth_api
    monkeypatch.setattr(auth_api, "verify_google_id_token",
                        lambda cred: {"sub": "g-123", "email": "newbie@gmail.com", "name": "New Bie"})
    r = client.post("/api/v1/auth/google", json={"credential": "x"})
    assert r.status_code == 200 and r.json()["status"] == "registration_required"
    assert r.json()["access_token"] is None
    signup = r.json()["signup_token"]
    # the sign-up token is not a session
    assert client.get("/api/v1/auth/me", headers=H(signup)).status_code == 401

    r = client.post("/api/v1/auth/register", json={
        "full_name": "New Bie", "requested_role": "DUMPER_OWNER", "google_signup_token": signup})
    assert r.status_code == 201
    r = client.post("/api/v1/auth/google", json={"credential": "x"})
    assert r.status_code == 403  # pending approval

    # an existing approved account with the same verified email signs in and gets linked
    monkeypatch.setattr(auth_api, "verify_google_id_token",
                        lambda cred: {"sub": "g-999", "email": "ob@t.pk", "name": "Owner B"})
    r = client.post("/api/v1/auth/google", json={"credential": "x"})
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers=H(r.json()["access_token"])).json()
    assert me["role"] == "DUMPER_OWNER"


# ── Dashboards & Excel ───────────────────────────────────────────────────────

def test_dashboards_and_excel_exports_for_every_role(client, world):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    _submit_contract(client, world, dumpers=2)  # a fresh one awaiting review

    d = client.get("/api/v1/dashboard/me", headers=H(admin)).json()["stats"]
    assert d["new_contracts"] == 1 and d["pending_contract_reviews"] == 1
    assert d["unfilled_dumpers"] == 3  # 10 required, 7 allocated
    assert d["total_fuel_providers"] == 2 and d["total_material_providers"] == 1

    a = client.get("/api/v1/dashboard/me", headers=H(am)).json()["stats"]
    assert a["total_dumpers"] == 5 and a["offers_received"] == 1 and a["offers_confirmed"] == 1
    assert a["busy_dumpers"] == 1 and a["available_dumpers"] == 4

    c = client.get("/api/v1/dashboard/me", headers=H(login(client, "c1@t.pk"))).json()
    assert c["stats"]["total_gross_fare"] == 0  # transporter fares hidden from contractors
    assert c["stats"]["total_contracts"] == 2

    for email in ("admin@t.pk", "am@t.pk", "ob@t.pk", "c1@t.pk", "driver@t.pk", "pump@t.pk", "plant@t.pk"):
        r = client.get("/api/v1/dashboard/export", headers=H(login(client, email)))
        assert r.status_code == 200, (email, r.text)
        wb = load_workbook(io.BytesIO(r.content))
        assert "Summary" in wb.sheetnames and "Trips" in wb.sheetnames, email
        headers = [c.value for c in wb["Trips"][4]]
        if email == "c1@t.pk":
            assert "Fare (PKR)" not in headers and "Adda" not in headers and "Commission (PKR)" not in headers
            assert "Offers" not in wb.sheetnames
        if email in ("am@t.pk", "ob@t.pk"):
            assert "Contractor" not in headers
        if email == "admin@t.pk":
            assert {"Bills", "Offers", "Contracts", "Fuel", "Material loadings"} <= set(wb.sheetnames)


def test_per_ton_fare_follows_measurement_and_completion_rules(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(
        client, world, admin, rate=2000, rate_unit="PER_TON", commission_type="PERCENTAGE",
        commission_rate=0.05, commission_amount=None)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    trip_id = r.json()["trips"][0]["id"]
    t = db.query(Trip).filter(Trip.id == uuid.UUID(trip_id)).first()
    assert t.gross_fare is None  # unknown until weighed

    def move(to):
        return client.post(f"/api/v1/trips/{trip_id}/transition", headers=H(am), json={"to_status": to})

    assert move("BUILTY_ISSUED").status_code == 200
    assert client.get(f"/api/v1/contracts/{contract['id']}", headers=H(admin)).json()["status"] == "IN_PROGRESS"
    for s in ("LOADING", "LOADED", "ON_ROUTE"):
        assert move(s).status_code == 200, s

    r = client.post(f"/api/v1/trips/{trip_id}/measurement", headers=H(am), json={
        "trip_id": trip_id, "gross_weight_kg": 57610, "tare_weight_kg": 13505, "receipt_number": "WB-1"})
    assert r.status_code == 201 and r.json()["net_tons"] == 44.105
    r = client.post(f"/api/v1/trips/{trip_id}/measurement", headers=H(am), json={
        "trip_id": trip_id, "gross_weight_kg": 10000, "tare_weight_kg": 13505})
    assert r.status_code == 422  # tare > gross rejected
    db.expire_all()
    t = db.query(Trip).filter(Trip.id == uuid.UUID(trip_id)).first()
    assert Decimal(str(t.gross_fare)) == Decimal("88210.00")          # 2,000 × 44.105 t
    assert Decimal(str(t.commission_amount)) == Decimal("4410.50")   # 5 %
    assert Decimal(str(t.net_dumper_payment)) == Decimal("83799.50")

    m_id = client.get(f"/api/v1/trips/{trip_id}/measurement", headers=H(am)).json()[0]["id"]
    assert client.post(f"/api/v1/measurements/{m_id}/verify", headers=H(am)).status_code == 200
    assert move("PAYMENT_PENDING").status_code == 200
    client.post("/api/v1/bills/mark-paid", headers=H(admin), json={"bill_type": "TRANSPORTER", "ref_id": trip_id})
    db.expire_all()  # fully paid -> the trip moves to PAID by itself
    assert db.query(Trip).filter(Trip.id == uuid.UUID(trip_id)).first().trip_status.value == "PAID"
    r = move("COMPLETED")
    assert r.status_code == 400 and "reaching" in _err(r).lower()  # delivery not recorded yet
    assert client.post(f"/api/v1/trips/{trip_id}/reaching", headers=H(am),
                       json={"receiver_name": "Site Gate"}).status_code == 201
    assert move("COMPLETED").status_code == 200
