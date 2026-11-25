"""Pytest configuration and fixtures."""
from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_hdmc.db")
# Empty REDIS_URL = the DB-backed kv store, so tests need no Redis server.
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only")
# Never upload test files to the real Cloudinary account from backend/.env.
os.environ["CLOUDINARY_URL"] = ""
# Never send real emails from tests (backend/.env has the live Gmail settings).
for _k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ[_k] = ""
os.environ.setdefault("STORAGE_PATH", "./test_storage")

from app.main import app
from app.core.limiter import limiter

# Login is rate-limited to 5/minute; tests sign in far more often than that.
limiter.enabled = False
from app.database import get_db
from app.models.base import Base
from app.models.user import User, UserRole
from app.models.contractor import Contractor
from app.models.adda import Adda, AddaManager
from app.models.dumper_owner import DumperOwner
from app.auth.password import hash_password

# TEST_DATABASE_URL lets the suite run against a real Postgres too.
TEST_DB = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_hdmc.db")
engine = create_engine(TEST_DB, connect_args={"check_same_thread": False} if TEST_DB.startswith("sqlite") else {})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db(setup_db):
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def contractor_users(db):
    u1 = User(
        email="c1@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Contractor One",
        role=UserRole.CONTRACTOR,
    )
    u2 = User(
        email="c2@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Contractor Two",
        role=UserRole.CONTRACTOR,
    )
    db.add_all([u1, u2])
    db.flush()
    c1 = Contractor(name="C1 Co", user_id=u1.id)
    c2 = Contractor(name="C2 Co", user_id=u2.id)
    db.add_all([c1, c2])
    db.commit()
    return u1, u2, c1, c2


@pytest.fixture
def adda_manager_users(db):
    """Two Adda Managers, each running their own adda — used for cross-tenant
    mutation tests on the trip sub-resource endpoints (payments, royalty, fuel,
    reaching, measurements)."""
    a1 = Adda(name="Adda One")
    a2 = Adda(name="Adda Two")
    db.add_all([a1, a2])
    db.flush()

    u1 = User(
        email="am1@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Manager One",
        role=UserRole.ADDA_MANAGER,
    )
    u2 = User(
        email="am2@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Manager Two",
        role=UserRole.ADDA_MANAGER,
    )
    db.add_all([u1, u2])
    db.flush()

    m1 = AddaManager(adda_id=a1.id, user_id=u1.id, name="Manager One")
    m2 = AddaManager(adda_id=a2.id, user_id=u2.id, name="Manager Two")
    db.add_all([m1, m2])
    db.commit()
    return u1, u2, a1, a2


@pytest.fixture
def dumper_owner_users(db):
    o1 = DumperOwner(name="Owner One")
    o2 = DumperOwner(name="Owner Two")
    db.add_all([o1, o2])
    db.flush()

    u1 = User(
        email="do1@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Owner One User",
        role=UserRole.DUMPER_OWNER,
    )
    u2 = User(
        email="do2@test.pk",
        password_hash=hash_password("Pass@1234"),
        full_name="Owner Two User",
        role=UserRole.DUMPER_OWNER,
    )
    db.add_all([u1, u2])
    db.flush()
    o1.user_id = u1.id
    o2.user_id = u2.id
    db.commit()
    return u1, u2, o1, o2


def login(client, email: str, password: str = "Pass@1234") -> str:
    resp = client.post("/api/v1/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
