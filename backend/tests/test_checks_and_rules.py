"""2026-10-14 rules: royalty / material / fuel deducted from the transporter's
fare, the pump / source / contractor checks, the pay order and automatic
completion, HDMC editing the timeline, contractor <-> HDMC payment ticks and
Excel, one account per email, password and form rules."""
from __future__ import annotations

import io
import uuid
from decimal import Decimal

from openpyxl import load_workbook

from app.models.trip import Trip
from app.models.user import User
from tests.conftest import login
from tests.test_offer_workflow import H, _allocated, _err, world  # noqa: F401  (fixture)


def _owner_trip(client, world, admin):
    """A trip on Owner B's allocation, driven by Driver B (who has a login)."""
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Owner B']['id']}/assign", headers=H(ob), json={
        "assignments": [{"dumper_id": str(world["b_dumpers"][0].id), "driver_id": str(world["driver_b"].id)}]})
    assert r.status_code == 200, r.text
    return contract, r.json()["trips"][0], ob


def _checks(client, token, trip_id):
    return {c["key"]: c for c in client.get(f"/api/v1/trips/{trip_id}", headers=H(token)).json()["checks"]}


def test_full_trip_checks_deductions_pay_order_and_completion(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, trip, ob = _owner_trip(client, world, admin)
    tid, code = trip["id"], trip["dispatch_code"]
    pump, plant, driver, c1 = (login(client, e) for e in ("pump@t.pk", "plant@t.pk", "driver@t.pk", "c1@t.pk"))

    c = _checks(client, admin, tid)
    assert c["contract"]["state"] == "ok"
    assert c["fuel"]["state"] == c["material"]["state"] == c["delivery"]["state"] == "none"

    # The pump's own entry is its check
    r = client.post("/api/v1/fuel-station/transactions", headers=H(pump),
                    json={"dispatch_code": code, "fuel_liters": 50, "fuel_amount": 15000, "receipt_number": "P-1"})
    assert r.status_code == 201 and r.json()["confirmed"] is True
    # HDMC enters a second slip for the pump: waits for the pump's check
    r = client.post(f"/api/v1/trips/{tid}/fuel", headers=H(admin),
                    json={"fuel_amount": 5000, "fuel_liters": 15, "fuel_provider": "FUEL_STATION"})
    assert r.status_code == 201 and r.json()["confirmed_at"] is None
    second_fuel = r.json()["id"]
    assert _checks(client, admin, tid)["fuel"] | {} == {"key": "fuel", "state": "pending", "confirmed": 1, "total": 2}
    assert client.post(f"/api/v1/fuel-records/{second_fuel}/confirm",
                       headers=H(login(client, "pump2@t.pk"))).status_code == 404  # another pump
    assert client.post(f"/api/v1/fuel-records/{second_fuel}/confirm", headers=H(ob)).status_code == 403
    assert client.post(f"/api/v1/fuel-records/{second_fuel}/confirm", headers=H(pump)).status_code == 200
    assert _checks(client, admin, tid)["fuel"]["state"] == "ok"

    # Material source records its loading -> confirmed and deducted
    r = client.post("/api/v1/material-loadings", headers=H(plant), json={
        "dispatch_code": code, "quantity": 40, "quantity_unit": "tons", "amount": 20000, "receipt_number": "CR-9"})
    assert r.status_code == 201 and r.json()["confirmed"] is True and r.json()["deduct_from_fare"] is True
    assert _checks(client, admin, tid)["material"]["state"] == "ok"
    # Royalty paid by HDMC -> deducted; a contractor-paid royalty never is
    assert client.post(f"/api/v1/trips/{tid}/royalty", headers=H(admin), json={"paid_by": "HDMC"}).status_code == 201
    r = client.post(f"/api/v1/trips/{tid}/royalty", headers=H(admin), json={"paid_by": "CONTRACTOR", "amount": 999})
    assert r.json()["deduct_from_fare"] is False

    t = db.query(Trip).filter(Trip.id == uuid.UUID(tid)).first()
    db.refresh(t)
    # 85,000 fare − 2,000 commission − 20,000 fuel − 42,000 royalty − 20,000 material
    assert Decimal(str(t.fuel_amount)) == Decimal("20000")
    assert Decimal(str(t.royalty_deducted)) == Decimal("42000")
    assert Decimal(str(t.material_deducted)) == Decimal("20000")
    assert Decimal(str(t.net_dumper_payment)) == Decimal("1000")
    # Owner sees its deductions; the contractor sees none of the money, only its checks
    ob_view = client.get(f"/api/v1/trips/{tid}", headers=H(ob)).json()
    assert ob_view["material_loadings"][0]["amount"] == 20000 and ob_view["material_deducted"] == 20000
    c_view = client.get(f"/api/v1/trips/{tid}", headers=H(c1)).json()
    assert "material_deducted" not in c_view and "net_dumper_payment" not in c_view
    assert {x["key"] for x in c_view["checks"]} == {"contract", "delivery"}

    # Drive to site; the driver records reaching
    for s in ("BUILTY_ISSUED", "LOADING", "LOADED", "ON_ROUTE"):
        assert client.post(f"/api/v1/trips/{tid}/transition", headers=H(admin), json={"to_status": s}).status_code == 200
    r = client.post(f"/api/v1/trips/{tid}/reaching", headers=H(driver), json={"receiver_name": "Site Gate"})
    assert r.status_code == 201, r.text
    db.expire_all()
    assert db.query(Trip).filter(Trip.id == uuid.UUID(tid)).first().trip_status.value == "REACHED"
    assert _checks(client, admin, tid)["delivery"]["state"] == "pending"

    # Only the contractor (or HDMC) can do the delivery check
    assert client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(driver),
                       json={"material_ok": True, "weight_ok": True}).status_code == 403
    assert client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(login(client, "c2@t.pk")),
                       json={"material_ok": True, "weight_ok": True}).status_code == 404
    r = client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(c1),
                    json={"material_ok": True, "weight_ok": True})
    assert r.status_code == 200 and r.json()["status"] == "VERIFIED"
    db.expire_all()
    assert db.query(Trip).filter(Trip.id == uuid.UUID(tid)).first().trip_status.value == "PAYMENT_PENDING"
    r = client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(c1), json={"material_ok": False, "weight_ok": True})
    assert r.status_code == 400  # locked once confirmed

    # Pay order is ready; paying it completes the trip by itself
    bill = next(b for b in client.get("/api/v1/bills?bill_type=TRANSPORTER", headers=H(admin)).json()["items"]
                if b["trip_id"] == tid)
    assert bill["delivery_confirmed"] is True and bill["amount"] == 1000
    assert client.post("/api/v1/bills/mark-paid", headers=H(admin),
                       json={"bill_type": "TRANSPORTER", "ref_id": tid}).status_code == 200
    db.expire_all()
    t = db.query(Trip).filter(Trip.id == uuid.UUID(tid)).first()
    assert t.trip_status.value == "COMPLETED" and t.payment_status.value == "PAID"


def test_delivery_problem_holds_the_pay_order(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, trip, ob = _owner_trip(client, world, admin)
    tid = trip["id"]
    c1 = login(client, "c1@t.pk")
    r = client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(c1), json={"material_ok": True, "weight_ok": True})
    assert r.status_code == 400  # the dumper hasn't left yet
    for s in ("BUILTY_ISSUED", "LOADING", "LOADED", "ON_ROUTE"):
        client.post(f"/api/v1/trips/{tid}/transition", headers=H(admin), json={"to_status": s})
    r = client.post(f"/api/v1/trips/{tid}/delivery-check", headers=H(c1),
                    json={"material_ok": True, "weight_ok": False, "remarks": "2 tons short"})
    assert r.status_code == 200 and r.json()["status"] == "REACHED" and r.json()["weight_ok"] is False
    c = _checks(client, admin, tid)["delivery"]
    assert c["state"] == "problem" and c["remarks"] == "2 tons short"
    db.expire_all()
    assert db.query(Trip).filter(Trip.id == uuid.UUID(tid)).first().trip_status.value == "REACHED"
    notes = client.get("/api/v1/notifications", headers=H(admin)).json()["items"]
    assert any("Delivery problem" in n["title"] for n in notes)


def test_admin_can_set_any_timeline_step(client, world, db):
    admin = login(client, "admin@t.pk")
    contract, offer, rec, am, ob = _allocated(client, world, admin)
    r = client.post(f"/api/v1/offers/{offer['id']}/recipients/{rec['Sargodha Adda']['id']}/assign", headers=H(am),
                    json={"assignments": [{"dumper_id": str(world["adda_dumpers"][0].id)}]})
    tid = r.json()["trips"][0]["id"]

    def move(tok, to):
        return client.post(f"/api/v1/trips/{tid}/transition", headers=H(tok), json={"to_status": to})

    assert move(am, "LOADING").status_code == 400            # adda: one step at a time
    assert move(admin, "ON_ROUTE").status_code == 200        # HDMC: jump forward
    assert move(am, "LOADED").status_code == 400             # adda: never back
    assert move(admin, "BUILTY_ISSUED").status_code == 200   # HDMC: go back
    assert move(admin, "BUILTY_ISSUED").status_code == 400   # already there
    assert move(admin, "REACHED").status_code == 200
    r = move(admin, "PAID")
    assert r.status_code == 400 and "payment" in _err(r).lower()  # money steps need a payment
    # back into an active step needs the dumper free
    other = client.post("/api/v1/trips/", headers=H(admin), json={
        "trip_date": "2026-10-14", "dumper_id": str(world["adda_dumpers"][0].id)})
    assert other.status_code == 201
    assert move(admin, "ON_ROUTE").status_code == 409


def test_contract_payment_ticks_and_excel(client, world):
    admin = login(client, "admin@t.pk")
    contract, trip, ob = _owner_trip(client, world, admin)
    c1, c2 = login(client, "c1@t.pk"), login(client, "c2@t.pk")
    cid = contract["id"]

    got = client.get(f"/api/v1/contracts/{cid}", headers=H(c1)).json()
    assert got["deal_value"] == 95000 * 10 and got["amount_due"] == 0
    assert got["contractor_paid_confirmed_at"] is None and got["admin_received_confirmed_at"] is None

    r = client.post(f"/api/v1/contracts/{cid}/payment-confirm", headers=H(c1), json={"confirmed": True})
    assert r.status_code == 200 and r.json()["contractor_paid_confirmed_at"] and not r.json()["admin_received_confirmed_at"]
    assert client.post(f"/api/v1/contracts/{cid}/payment-confirm", headers=H(c2), json={}).status_code == 404
    assert client.post(f"/api/v1/contracts/{cid}/payment-confirm", headers=H(ob), json={}).status_code in (403, 404)
    r = client.post(f"/api/v1/contracts/{cid}/payment-confirm", headers=H(admin), json={"confirmed": True})
    assert r.json()["admin_received_confirmed_at"] and r.json()["contractor_paid_confirmed_at"]

    for tok, expect in ((admin, 1), (c1, 1), (c2, 0)):
        r = client.get("/api/v1/contracts/export", headers=H(tok))
        assert r.status_code == 200
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb["Contracts"]
        rows = [row for row in ws.iter_rows(min_row=6, values_only=True) if row[0] and row[0] != "TOTAL"]
        assert len(rows) == expect
        if expect:
            assert rows[0][0] == contract["contract_number"] and rows[0][17].startswith("Yes")
            assert rows[0][18].startswith("Yes")
            assert "Trips" in wb.sheetnames
    assert client.get("/api/v1/contracts/export", headers=H(ob)).status_code == 403


def test_email_used_once_and_password_rules(client, world, db):
    base = {"full_name": "Ali Raza", "requested_role": "CONTRACTOR", "phone": "0300-1234567"}
    r = client.post("/api/v1/auth/register", json={**base, "email": "ali.raza@gmail.com", "password": "short1"})
    assert r.status_code == 400 and "8 characters" in _err(r)
    r = client.post("/api/v1/auth/register", json={**base, "email": "ali.raza@gmail.com", "password": "onlyletters"})
    assert r.status_code == 400 and "letters and numbers" in _err(r)
    r = client.post("/api/v1/auth/register", json={**base, "email": "ali.raza@gmail.com", "password": "aliraza123"})
    assert r.status_code == 400  # contains the email name
    r = client.post("/api/v1/auth/register", json={**base, "email": "ali.raza@gmail.com", "password": "Kh7#tree-road"})
    assert r.status_code == 201, r.text
    u = db.query(User).filter(User.email == "ali.raza@gmail.com").first()
    assert u.email_key == "aliraza@gmail.com" and u.phone == "03001234567"

    # the same Gmail inbox in another spelling, or after rejection/deletion, can't be reused
    for email in ("ali.raza@gmail.com", "AliRaza@gmail.com", "a.li.raza+hdmc@googlemail.com"):
        r = client.post("/api/v1/auth/register", json={**base, "email": email, "password": "Kh7#tree-road"})
        assert r.status_code == 400 and "already been used" in _err(r), email
    admin = login(client, "admin@t.pk")
    client.post(f"/api/v1/users/{u.id}/reject", headers=H(admin), json={"reason": "test"})
    r = client.post("/api/v1/users/", headers=H(admin), json={
        "email": "aliraza@gmail.com", "full_name": "Ali", "password": "Kh7#tree-road", "role": "CONTRACTOR"})
    assert r.status_code == 400 and "already been used" in _err(r)

    # change password: rules + must differ
    tok = login(client, "c1@t.pk")
    r = client.post("/api/v1/users/me/change-password", headers=H(tok),
                    json={"current_password": "Pass@1234", "new_password": "Pass@1234"})
    assert r.status_code == 400 and "different" in _err(r)
    r = client.post("/api/v1/users/me/change-password", headers=H(tok),
                    json={"current_password": "Pass@1234", "new_password": "password123"})
    assert r.status_code == 400
    assert client.post("/api/v1/users/me/change-password", headers=H(tok),
                       json={"current_password": "Pass@1234", "new_password": "Brick9road"}).status_code == 200


def test_form_restrictions(client, world):
    admin = login(client, "admin@t.pk")
    owner_id = str(world["owner_b"].id)
    r = client.post("/api/v1/drivers/", headers=H(admin), json={"owner_id": owner_id, "name": "12345", "phone": "123"})
    assert r.status_code == 422
    msg = _err(r)
    assert "Name must contain letters" in msg and "Pakistani number" in msg
    r = client.post("/api/v1/drivers/", headers=H(admin), json={
        "owner_id": owner_id, "name": "  Sajid   Khan ", "phone": "+92 321 7654321", "cnic": "3520212345671"})
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "Sajid Khan" and r.json()["phone"] == "03217654321"
    assert r.json()["cnic"] == "35202-1234567-1"
    r = client.post("/api/v1/drivers/", headers=H(admin), json={
        "owner_id": owner_id, "name": "Other Driver", "cnic": "35202-1234567-1"})
    assert r.status_code == 400 and "CNIC" in _err(r)
    r = client.post("/api/v1/dumpers/", headers=H(admin), json={"vehicle_number": "!!", "owner_id": owner_id})
    assert r.status_code == 422 and "Vehicle number" in _err(r)
    r = client.post("/api/v1/addas/", headers=H(admin), json={"name": "M/S Khan & Sons Adda", "email": ""})
    assert r.status_code == 201, r.text


def test_email_code_verification(client, world, db, monkeypatch):
    import re
    from app.config import settings
    from app.services import email_service
    sent = []
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(settings, "SMTP_USER", "hdmc@test")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "x")
    monkeypatch.setattr(email_service, "send_email", lambda to, subject, text, html=None: sent.append((to, text)) or True)

    r = client.post("/api/v1/auth/register", json={
        "full_name": "Bilal Ahmed", "email": "bilal.ahmed@gmail.com", "password": "Kh7#tree-road",
        "requested_role": "DUMPER_OWNER"})
    assert r.status_code == 201 and r.json()["verification_required"] is True
    code = re.search(r"\b(\d{6})\b", sent[-1][1]).group(1)
    u = db.query(User).filter(User.email == "bilal.ahmed@gmail.com").first()

    admin = login(client, "admin@t.pk")
    r = client.post(f"/api/v1/users/{u.id}/approve", headers=H(admin), json={"role": "DUMPER_OWNER", "create_new": True})
    assert r.status_code == 400 and "verified" in _err(r)

    wrong = "000000" if code != "000000" else "111111"
    r = client.post("/api/v1/auth/verify-email", json={"email": "bilal.ahmed@gmail.com", "code": wrong})
    assert r.status_code == 400 and "Wrong code" in _err(r)
    r = client.post("/api/v1/auth/verify-email", json={"email": "BilalAhmed@gmail.com", "code": code})
    assert r.status_code == 200
    db.expire_all()
    assert db.query(User).filter(User.id == u.id).first().email_verified_at is not None
    r = client.post(f"/api/v1/users/{u.id}/approve", headers=H(admin), json={"role": "DUMPER_OWNER", "create_new": True})
    assert r.status_code == 200, r.text

    # forgot password emails a link
    client.post("/api/v1/auth/forgot-password", json={"email": "bilal.ahmed@gmail.com"})
    assert "reset-password?token=" in sent[-1][1]
