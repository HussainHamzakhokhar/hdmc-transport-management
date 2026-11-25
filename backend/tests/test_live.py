"""Live updates: writes bump the data version that open screens poll."""
from app.core.live import is_data_change
from tests.conftest import login


def test_live_requires_login(client, contractor_users):
    assert client.get("/api/v1/live").status_code == 401


def test_live_version_changes_after_a_write(client, contractor_users):
    u1, _u2, _c1, _c2 = contractor_users
    h = {"Authorization": f"Bearer {login(client, u1.email)}"}
    first = client.get("/api/v1/live", headers=h).json()
    assert first["unread_count"] == 0

    client.post("/api/v1/notifications/read-all", headers=h)  # not a data change
    assert client.get("/api/v1/live", headers=h).json()["version"] == first["version"]

    client.patch("/api/v1/users/me", headers=h, json={"full_name": u1.full_name})
    assert client.get("/api/v1/live", headers=h).json()["version"] != first["version"]


def test_what_counts_as_a_change():
    assert is_data_change("POST", "/api/v1/contracts", 201)
    assert is_data_change("POST", "/api/v1/auth/register", 201)
    assert not is_data_change("POST", "/api/v1/contracts", 422)
    assert not is_data_change("GET", "/api/v1/contracts", 200)
    assert not is_data_change("POST", "/api/v1/auth/login", 200)
    assert not is_data_change("POST", "/api/v1/reports/fuel/export", 200)
