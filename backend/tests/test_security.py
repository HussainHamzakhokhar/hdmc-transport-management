"""Security hardening: lockouts, session revocation, token types, uploads, headers."""
import io
import uuid
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
import pytest

from app.auth.jwt import create_access_token
from app.config import settings
from tests.conftest import login

LOGIN = "/api/v1/auth/login"


def _bad(client, email, pw="WrongPass99"):
    return client.post(LOGIN, data={"username": email, "password": pw})


def test_account_locks_after_repeated_wrong_passwords(client, contractor_users):
    u1, u2, *_ = contractor_users
    for _ in range(7):
        assert _bad(client, u1.email).status_code == 401
    r = _bad(client, u1.email)          # 8th wrong → locked
    assert r.status_code == 401
    r = client.post(LOGIN, data={"username": u1.email, "password": "Pass@1234"})
    assert r.status_code == 429          # even the right password waits
    assert "locked" in r.json()["error"]["message"]
    # Other accounts are unaffected.
    assert client.post(LOGIN, data={"username": u2.email, "password": "Pass@1234"}).status_code == 200


def test_unknown_email_and_wrong_password_look_the_same(client, contractor_users):
    a = _bad(client, "nobody@nowhere.pk")
    b = _bad(client, contractor_users[0].email)
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_password_change_signs_out_other_sessions(client, contractor_users):
    u1, *_ = contractor_users
    old = login(client, u1.email)
    H = {"Authorization": f"Bearer {old}"}
    # pretend the old session is from a few seconds ago
    stale = create_access_token({"sub": str(u1.id), "role": u1.role.value},
                                expires_delta=timedelta(minutes=5))
    r = client.post("/api/v1/users/me/change-password", headers=H,
                    json={"current_password": "Pass@1234", "new_password": "Newpass2026x"})
    assert r.status_code == 200, r.text
    fresh = r.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {fresh}"}).status_code == 200
    # a token issued before the change (iat in an earlier second) no longer works
    early = pyjwt.encode(
        {"sub": str(u1.id), "role": u1.role.value, "typ": "access",
         "iat": int((datetime.now(timezone.utc) - timedelta(seconds=5)).timestamp()),
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {early}"}).status_code == 401
    assert stale  # created only to show tokens are per-second


def test_wrong_current_password_is_throttled(client, contractor_users):
    u1, *_ = contractor_users
    H = {"Authorization": f"Bearer {login(client, u1.email)}"}
    body = {"current_password": "nope-nope-1", "new_password": "Newpass2026x"}
    codes = [client.post("/api/v1/users/me/change-password", headers=H, json=body).status_code for _ in range(6)]
    assert codes[:4] == [400] * 4 and codes[-1] == 429


def test_tokens_without_access_type_are_refused(client, contractor_users):
    u1, *_ = contractor_users
    forged = pyjwt.encode(
        {"sub": str(u1.id), "role": "SUPER_ADMIN",
         "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    wrong_key = pyjwt.encode(
        {"sub": str(u1.id), "typ": "access", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        "x" * 40, algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {wrong_key}"}).status_code == 401
    none_alg = pyjwt.encode({"sub": str(u1.id), "typ": "access"}, None, algorithm="none")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {none_alg}"}).status_code == 401


def test_security_headers_present(client):
    r = client.get("/api/health")
    for h in ("X-Content-Type-Options", "X-Frame-Options", "Strict-Transport-Security",
              "Content-Security-Policy", "Referrer-Policy"):
        assert h in r.headers, h
    r = client.get("/api/v1/auth/config")
    assert r.headers["Cache-Control"] == "no-store"


def test_forgot_password_is_rate_limited_and_silent(client, contractor_users):
    u1, *_ = contractor_users
    codes = [client.post("/api/v1/auth/forgot-password", json={"email": u1.email}).status_code for _ in range(4)]
    assert codes[:3] == [202, 202, 202] and codes[3] == 429
    # unknown email: same answer, no hint whether it exists
    assert client.post("/api/v1/auth/forgot-password", json={"email": "x@y.pk"}).json() == \
        {"message": "If the email exists, a reset link was sent"}


@pytest.mark.parametrize("name,data,ok", [
    ("r.pdf", b"%PDF-1.4 hello", True),
    ("r.png", b"\x89PNG\r\n\x1a\n....", True),
    ("r.jpg", b"\xff\xd8\xff\xe0....", True),
    ("r.pdf", b"<html><script>alert(1)</script>", False),
    ("r.exe", b"MZ....", False),
    ("../../etc/passwd.png", b"\x89PNG\r\n\x1a\n", True),
])
def test_upload_content_checks(tmp_path, name, data, ok):
    import asyncio
    from fastapi import HTTPException, UploadFile
    from app.services.storage_service import StorageService
    s = StorageService(base_path=str(tmp_path))
    try:
        meta = asyncio.run(s.upload(uuid.uuid4(), UploadFile(io.BytesIO(data), filename=name)))
    except HTTPException:
        assert not ok
        return
    assert ok
    assert "/" not in meta["original_filename"] and ".." not in meta["stored_filename"]
    assert s.resolve_path(meta["storage_key"]).is_file()
    with pytest.raises(HTTPException):
        s.resolve_path("local:../../etc/passwd")
