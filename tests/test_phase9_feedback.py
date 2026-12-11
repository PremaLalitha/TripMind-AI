"""Automated tests for Phase 9: Post-Trip Feedback collection & completed-trip enforcement."""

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
    db_file = tmp_path / "test_phase9.db"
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
            json={"email": "a9@example.com", "username": "user_a9", "password": "Password123!"},
        ).json()
        user_b = client.post(
            "/api/auth/register",
            json={"email": "b9@example.com", "username": "user_b9", "password": "Password123!"},
        ).json()
        yield (
            client,
            {"Authorization": f"Bearer {user_a['access_token']}"},
            {"Authorization": f"Bearer {user_b['access_token']}"},
        )

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_feedback_rejected_for_incomplete_trip_and_allowed_once_completed(
    client_with_users,
) -> None:
    """Only completed trips can submit post-trip feedback as travel-experience evidence."""
    client, headers_a, headers_b = client_with_users

    trip = client.post(
        "/api/trips",
        headers=headers_a,
        json={
            "destination": "Kerala",
            "origin": "Chennai",
            "duration_days": 4,
            "budget_amount": 20000,
        },
    ).json()
    trip_id = trip["id"]

    # Should fail while trip status is "planning"
    rejected = client.post(
        "/api/feedback",
        headers=headers_a,
        json={
            "trip_id": trip_id,
            "overall_rating": 4,
            "enjoyed_places": ["Munnar tea gardens"],
            "journey_tiring": True,
        },
    )
    assert rejected.status_code == 400
    assert "completed" in rejected.json()["detail"].lower()

    # Mark trip completed
    comp = client.post(f"/api/trips/{trip_id}/complete", headers=headers_a)
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # Now feedback succeeds and records is_completed_trip_evidence=True
    created = client.post(
        "/api/feedback",
        headers=headers_a,
        json={
            "trip_id": trip_id,
            "overall_rating": 4,
            "enjoyed_places": ["Munnar tea gardens", "Alleppey backwaters"],
            "disliked_activities": ["Long bus transfer"],
            "journey_tiring": True,
            "itinerary_too_busy": True,
            "budget_realistic": True,
            "accommodation_satisfactory": True,
            "preferred_changes": "Fewer destinations with shorter journeys",
            "free_text_notes": "Loved nature spots, but packing 4 cities in 4 days was hectic.",
        },
    )
    assert created.status_code == 201
    fb = created.json()
    assert fb["is_completed_trip_evidence"] is True
    assert fb["trip_destination"] == "Kerala"
    assert fb["journey_tiring"] is True
    assert fb["itinerary_too_busy"] is True

    # Rating validation (1..5)
    invalid_rating = client.post(
        "/api/feedback",
        headers=headers_a,
        json={"trip_id": trip_id, "overall_rating": 7},
    )
    assert invalid_rating.status_code == 422

    # List endpoints
    all_fb = client.get("/api/feedback", headers=headers_a).json()
    assert len(all_fb) == 1
    trip_fb = client.get(f"/api/feedback/trip/{trip_id}", headers=headers_a).json()
    assert len(trip_fb) == 1

    # User B isolation
    assert client.get(f"/api/feedback/trip/{trip_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/feedback/{fb['id']}", headers=headers_b).status_code == 404
    assert client.get("/api/feedback", headers=headers_b).json() == []
