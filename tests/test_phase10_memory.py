"""Automated tests for Phase 10: Persistent Travel Memory & Memory Dashboard."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import get_db, init_db
from backend.main import create_app


@pytest.fixture()
def client_with_users(tmp_path: Path):
    """Provide an isolated SQLite DB and two authenticated users."""
    db_file = tmp_path / "test_phase10.db"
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

    with TestClient(test_app) as client:
        user_a = client.post(
            "/api/auth/register",
            json={"email": "a10@example.com", "username": "user_a10", "password": "Password123!"},
        ).json()
        user_b = client.post(
            "/api/auth/register",
            json={"email": "b10@example.com", "username": "user_b10", "password": "Password123!"},
        ).json()
        yield (
            client,
            {"Authorization": f"Bearer {user_a['access_token']}"},
            {"Authorization": f"Bearer {user_b['access_token']}"},
        )

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_memory_extracted_from_completed_kerala_feedback_without_one_time_leaks(
    client_with_users,
) -> None:
    """Submitting completed-trip feedback learns durable preferences and excludes destinations/dates."""
    client, headers_a, headers_b = client_with_users

    trip = client.post(
        "/api/trips",
        headers=headers_a,
        json={
            "destination": "Kerala",
            "origin": "Chennai",
            "duration_days": 4,
            "budget_amount": 18000,
        },
    ).json()
    trip_id = trip["id"]
    client.post(f"/api/trips/{trip_id}/complete", headers=headers_a)

    # Submit Module 8 Kerala feedback
    fb_res = client.post(
        "/api/feedback",
        headers=headers_a,
        json={
            "trip_id": trip_id,
            "overall_rating": 4,
            "enjoyed_places": ["Munnar tea gardens", "Nature viewpoints"],
            "disliked_activities": ["Crowded market", "Long bus transfer"],
            "journey_tiring": True,
            "itinerary_too_busy": True,
            "budget_realistic": True,
            "accommodation_satisfactory": True,
            "preferred_changes": "Fewer destinations with relaxed pace next time",
            "free_text_notes": "Visited Kerala in December 2026; loved peaceful nature.",
        },
    )
    assert fb_res.status_code == 201

    dash = client.get("/api/memories/dashboard", headers=headers_a).json()
    assert dash["completed_trips_count"] == 1
    assert dash["total_memories"] >= 5

    all_values = [
        m["preference_value"].lower()
        for m in (dash["positive_memories"] + dash["negative_memories"])
    ]
    assert any("nature" in v for v in all_values)
    assert any("shorter journeys" in v or "long journeys tiring" in v for v in all_values)
    assert any("relaxed" in v or "fewer destinations" in v for v in all_values)
    assert any("crowded" in v for v in all_values)
    assert any("budget" in v for v in all_values)

    # One-time destination ("kerala", "munnar") or date ("2026", "december") must never leak
    for v in all_values:
        assert "kerala" not in v
        assert "munnar" not in v
        assert "2026" not in v
        assert "december" not in v

    # Idempotent sync should not duplicate memories
    before_count = dash["total_memories"]
    synced = client.post("/api/memories/sync-from-feedback", headers=headers_a).json()
    assert len(synced) == before_count

    # User B remains completely isolated
    dash_b = client.get("/api/memories/dashboard", headers=headers_b).json()
    assert dash_b["total_memories"] == 0
    assert dash_b["completed_trips_count"] == 0


def test_manual_memory_crud_validation_and_user_isolation(client_with_users) -> None:
    """Users can add, edit, pause, and delete memories, while one-time entries are rejected."""
    client, headers_a, headers_b = client_with_users

    # Reject one-time destination/date
    bad_mem = client.post(
        "/api/memories",
        headers=headers_a,
        json={
            "preference_category": "destination",
            "preference_value": "Visit Ooty in December 2026",
            "polarity": "positive",
        },
    )
    assert bad_mem.status_code == 400

    # Create valid durable preference
    created = client.post(
        "/api/memories",
        headers=headers_a,
        json={
            "preference_category": "pace",
            "preference_value": "prefers unhurried morning starts",
            "polarity": "positive",
        },
    )
    assert created.status_code == 201
    mem_id = created.json()["id"]

    # Edit and pause
    edited = client.patch(
        f"/api/memories/{mem_id}",
        headers=headers_a,
        json={"preference_value": "prefers relaxed mornings", "is_active": False},
    )
    assert edited.status_code == 200
    assert edited.json()["preference_value"] == "prefers relaxed mornings"
    assert edited.json()["is_active"] is False

    # User B cannot edit or delete User A's memory
    assert (
        client.patch(
            f"/api/memories/{mem_id}",
            headers=headers_b,
            json={"is_active": True},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/memories/{mem_id}", headers=headers_b).status_code == 404

    # User A deletes cleanly
    assert client.delete(f"/api/memories/{mem_id}", headers=headers_a).status_code == 200
    assert client.get("/api/memories", headers=headers_a).json() == []
