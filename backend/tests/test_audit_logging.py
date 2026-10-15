"""Regression test for the audit-log commit-ordering bug: log_action() rows must
survive db.commit(), not be silently dropped when added to the session after the
transaction that should contain them has already closed."""
from datetime import date

from app.models.adda import Adda, AddaManager
from app.models.audit_log import AuditLog
from app.models.user import User, UserRole
from app.auth.password import hash_password
from tests.conftest import login


def test_trip_creation_persists_audit_log_row(client, db):
    adda = Adda(name="Test Adda")
    db.add(adda)
    db.flush()

    user = User(
        email="am@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Test Manager",
        role=UserRole.ADDA_MANAGER,
    )
    db.add(user)
    db.flush()
    db.add(AddaManager(adda_id=adda.id, user_id=user.id, name="Test Manager"))
    db.commit()

    token = login(client, user.email)
    resp = client.post(
        "/api/v1/trips/",
        json={"trip_date": date.today().isoformat(), "adda_id": str(adda.id)},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201, resp.text
    trip_id = resp.json()["id"]

    logs = db.query(AuditLog).filter(
        AuditLog.entity == "trip", AuditLog.entity_id == trip_id, AuditLog.action == "CREATE"
    ).all()
    assert len(logs) == 1, "audit_logs row for trip creation was not persisted"
