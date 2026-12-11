"""Automated tests for Phase 4: Authentication, JWT security, and Traveller Profile."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import get_db, init_db
from backend.main import create_app
from backend.models import User


@pytest.fixture()
def client(tmp_path: Path):
    """Create a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_phase4.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    init_db(target_engine=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client, TestingSession

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_register_hashes_password_and_leaves_unknown_preferences_empty(client) -> None:
    """Registration creates a hashed password and does not assume profile preferences."""
    test_client, TestingSession = client

    response = test_client.post(
        "/api/auth/register",
        json={
            "email": "meera@example.com",
            "username": "meera_k",
            "password": "StrongPassword123",
            "full_name": "Meera Krishnan",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "meera@example.com"
    assert data["user"]["username"] == "meera_k"
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]

    # Password in DB must be a bcrypt hash, not plaintext
    with TestingSession() as db:
        db_user = db.query(User).filter(User.email == "meera@example.com").first()
        assert db_user is not None
        assert db_user.password_hash != "StrongPassword123"
        assert db_user.password_hash.startswith("$2b$")

    # Profile must not guess unknown fields
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    profile_res = test_client.get("/api/profile", headers=headers)
    assert profile_res.status_code == 200
    profile = profile_res.json()
    assert profile["full_name"] == "Meera Krishnan"
    assert profile["starting_location"] is None
    assert profile["preferred_interests"] == []
    assert profile["preferred_pace"] is None
    assert profile["budget_preference"] is None
    assert profile["is_complete"] is False
    assert "starting_location" in profile["missing_fields"]


def test_duplicate_registration_rejected(client) -> None:
    """Duplicate email or username returns 409 Conflict."""
    test_client, _ = client
    payload = {
        "email": "rahul@example.com",
        "username": "rahul_dev",
        "password": "Password123!",
    }
    first = test_client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    dup_email = test_client.post(
        "/api/auth/register",
        json={"email": "rahul@example.com", "username": "other_user", "password": "Password123!"},
    )
    assert dup_email.status_code == 409

    dup_username = test_client.post(
        "/api/auth/register",
        json={"email": "other@example.com", "username": "rahul_dev", "password": "Password123!"},
    )
    assert dup_username.status_code == 409


def test_login_by_username_or_email_and_reject_bad_password(client) -> None:
    """Users can log in with either username or email; wrong password returns 401."""
    test_client, _ = client
    test_client.post(
        "/api/auth/register",
        json={"email": "anu@example.com", "username": "anu_trip", "password": "MySecret99"},
    )

    login_username = test_client.post(
        "/api/auth/login",
        json={"identifier": "anu_trip", "password": "MySecret99"},
    )
    assert login_username.status_code == 200
    assert "access_token" in login_username.json()

    login_email = test_client.post(
        "/api/auth/login",
        json={"identifier": "ANU@example.com", "password": "MySecret99"},
    )
    assert login_email.status_code == 200

    bad_password = test_client.post(
        "/api/auth/login",
        json={"identifier": "anu_trip", "password": "WrongPassword"},
    )
    assert bad_password.status_code == 401


def test_logout_revokes_token_and_protected_routes_require_auth(client) -> None:
    """Protected routes reject missing tokens and tokens revoked by logout."""
    test_client, _ = client

    assert test_client.get("/api/auth/me").status_code == 401
    assert test_client.get("/api/profile").status_code == 401

    reg = test_client.post(
        "/api/auth/register",
        json={"email": "karthik@example.com", "username": "karthik", "password": "Password123!"},
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_before = test_client.get("/api/auth/me", headers=headers)
    assert me_before.status_code == 200
    assert me_before.json()["username"] == "karthik"

    logout_res = test_client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_after = test_client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_profile_update_and_user_data_isolation(client) -> None:
    """Updating profile persists preferences and isolates data per user."""
    test_client, _ = client

    user_a = test_client.post(
        "/api/auth/register",
        json={"email": "usera@example.com", "username": "user_a", "password": "Password123!"},
    ).json()
    user_b = test_client.post(
        "/api/auth/register",
        json={"email": "userb@example.com", "username": "user_b", "password": "Password123!"},
    ).json()

    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    update_a = test_client.put(
        "/api/profile",
        headers=headers_a,
        json={
            "full_name": "Traveller A",
            "starting_location": "Chennai",
            "preferred_interests": ["nature", "backwaters"],
            "preferred_pace": "relaxed",
            "budget_preference": "budget",
            "accommodation_preference": "homestay",
            "transport_preference": "train",
        },
    )
    assert update_a.status_code == 200
    profile_a = update_a.json()
    assert profile_a["is_complete"] is True
    assert profile_a["missing_fields"] == []
    assert profile_a["starting_location"] == "Chennai"

    # User B's profile must remain completely separate and unaffected
    profile_b = test_client.get("/api/profile", headers=headers_b).json()
    assert profile_b["user_id"] != profile_a["user_id"]
    assert profile_b["starting_location"] is None
    assert profile_b["preferred_interests"] == []
    assert profile_b["is_complete"] is False
