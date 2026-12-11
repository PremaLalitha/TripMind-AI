"""Automated tests for Phase 8: Step-by-step planning, Llama itineraries, versioning & edits."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import get_db, init_db
from backend.main import create_app


@pytest.fixture()
def client_with_users(tmp_path: Path):
    """Provide an isolated SQLite DB and two authenticated users."""
    db_file = tmp_path / "test_phase8.db"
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
            json={"email": "a8@example.com", "username": "user_a8", "password": "Password123!"},
        ).json()
        user_b = client.post(
            "/api/auth/register",
            json={"email": "b8@example.com", "username": "user_b8", "password": "Password123!"},
        ).json()
        yield (
            client,
            {"Authorization": f"Bearer {user_a['access_token']}"},
            {"Authorization": f"Bearer {user_b['access_token']}"},
        )

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def _fake_llama_itinerary_json() -> dict:
    return {
        "content": json.dumps(
            {
                "title": "3-Day Relaxed Kerala Plan",
                "summary": "Balanced hill and backwater trip from Chennai.",
                "rationale": "Selected Kochi, Munnar, and Alleppey with modest daily drives.",
                "day_plans": [
                    {
                        "day_number": 1,
                        "destination": "Kochi",
                        "places_to_visit": ["Fort Kochi", "Marine Drive"],
                        "activities": ["Heritage walk", "Sunset ferry"],
                        "approx_travel_time": "1.5 hours local travel",
                        "estimated_expenses": 4000,
                        "rest_periods": "Afternoon hotel rest",
                    },
                    {
                        "day_number": 2,
                        "destination": "Munnar",
                        "places_to_visit": ["Tea Museum", "Mattupetty Dam"],
                        "activities": ["Tea plantation walk"],
                        "approx_travel_time": "4 hours drive",
                        "estimated_expenses": 5500,
                        "rest_periods": "Quiet evening at homestay",
                    },
                    {
                        "day_number": 3,
                        "destination": "Alleppey",
                        "places_to_visit": ["Vembanad Lake"],
                        "activities": ["Backwater boat ride"],
                        "approx_travel_time": "3.5 hours drive",
                        "estimated_expenses": 6000,
                        "rest_periods": "Relaxed midday houseboat rest",
                    },
                ],
            }
        ),
        "model": "llama3.2",
    }


def test_trip_from_conversation_and_nine_stage_progression(client_with_users) -> None:
    """Create a trip from a conversation and transition through planning stages."""
    client, headers_a, _headers_b = client_with_users

    conv_id = client.post(
        "/api/chat/conversations",
        headers=headers_a,
        json={"title": "New Travel Chat"},
    ).json()["id"]

    with patch(
        "backend.ai.travel_graph.generate_travel_reply",
        return_value={"content": "Where are you travelling from?", "model": "llama3.2"},
    ):
        client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_a,
            json={"message": "I want to visit Kerala for 3 days from Chennai."},
        )

    trip_res = client.post(f"/api/trips/from-conversation/{conv_id}", headers=headers_a)
    assert trip_res.status_code == 201
    trip = trip_res.json()
    assert trip["destination"] == "Kerala"
    assert trip["origin"] == "Chennai"
    assert trip["duration_days"] == 3
    assert trip["coordinates"]["name"] == "Kerala"

    stage_res = client.post(
        f"/api/trips/{trip['id']}/stage",
        headers=headers_a,
        json={"action": "advance"},
    )
    assert stage_res.status_code == 200
    assert stage_res.json()["planning_stage"] == "attraction_selection"


def test_llama_itinerary_generation_versioned_edits_day_regen_and_approval(
    client_with_users,
) -> None:
    """Verify v1 generation, v2 manual edits, v3 single-day regen, approval, and completion."""
    client, headers_a, headers_b = client_with_users

    trip = client.post(
        "/api/trips",
        headers=headers_a,
        json={
            "destination": "Kerala",
            "origin": "Chennai",
            "duration_days": 3,
            "travellers_count": 2,
            "budget_amount": 20000,
            "interests": ["nature", "backwaters"],
        },
    ).json()
    trip_id = trip["id"]

    # v1: Generate itinerary via Llama
    with patch(
        "backend.ai.itinerary_generator.generate_travel_reply",
        return_value=_fake_llama_itinerary_json(),
    ):
        gen_res = client.post(
            f"/api/trips/{trip_id}/generate-itinerary",
            headers=headers_a,
            json={"feedback_note": "Include tea gardens"},
        )
    assert gen_res.status_code == 200
    v1_trip = gen_res.json()
    assert v1_trip["active_itinerary"]["version"] == 1
    assert len(v1_trip["active_itinerary"]["day_plans"]) == 3
    assert v1_trip["active_itinerary"]["total_estimated_cost"] == 15500.0
    assert "Estimated costs only" in v1_trip["active_itinerary"]["cost_notes"]

    # v2: Add destination day & adjust budget
    days = v1_trip["active_itinerary"]["day_plans"]
    days.append(
        {
            "day_number": 4,
            "destination": "Varkala",
            "places_to_visit": ["Varkala Cliff"],
            "activities": ["Beach walk"],
            "approx_travel_time": "3 hours",
            "estimated_expenses": 3000,
            "rest_periods": "Sunset rest",
        }
    )
    edit_res = client.put(
        f"/api/trips/{trip_id}/itineraries/active",
        headers=headers_a,
        json={"day_plans": days, "budget_amount": 22000},
    )
    assert edit_res.status_code == 200
    v2_trip = edit_res.json()
    assert v2_trip["active_itinerary"]["version"] == 2
    assert v2_trip["duration_days"] == 4
    assert v2_trip["budget_amount"] == 22000.0
    assert v2_trip["active_itinerary"]["total_estimated_cost"] == 18500.0

    # v3: Regenerate Day 2 only using Llama
    regen_day_json = {
        "content": json.dumps(
            {
                "day_number": 2,
                "destination": "Thekkady",
                "places_to_visit": ["Periyar Lake"],
                "activities": ["Calm nature boat ride"],
                "approx_travel_time": "2 hours",
                "estimated_expenses": 4500,
                "rest_periods": "Afternoon lodge rest",
            }
        ),
        "model": "llama3.2",
    }
    with patch(
        "backend.ai.itinerary_generator.generate_travel_reply",
        return_value=regen_day_json,
    ):
        regen_res = client.post(
            f"/api/trips/{trip_id}/itineraries/regenerate-day",
            headers=headers_a,
            json={"day_number": 2, "instruction": "Swap Munnar for a calmer wildlife lake day"},
        )
    assert regen_res.status_code == 200
    v3_trip = regen_res.json()
    assert v3_trip["active_itinerary"]["version"] == 3
    assert v3_trip["active_itinerary"]["day_plans"][1]["destination"] == "Thekkady"
    assert v3_trip["active_itinerary"]["total_estimated_cost"] == 17500.0

    # All 3 versions are preserved in history
    versions = client.get(f"/api/trips/{trip_id}/itineraries", headers=headers_a).json()
    assert [v["version"] for v in versions] == [3, 2, 1]
    assert sum(1 for v in versions if v["is_active_version"]) == 1

    # Approve & mark completed
    approve_res = client.post(f"/api/trips/{trip_id}/itineraries/approve", headers=headers_a)
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"
    assert approve_res.json()["planning_stage"] == "final_itinerary_approval"
    assert approve_res.json()["active_itinerary"]["is_approved"] is True

    complete_res = client.post(f"/api/trips/{trip_id}/complete", headers=headers_a)
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"

    # Discovery catalog + User B isolation
    discover = client.get("/api/trips/discover/destinations", headers=headers_a)
    assert discover.status_code == 200
    assert len(discover.json()) >= 5

    assert client.get(f"/api/trips/{trip_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/trips/{trip_id}/itineraries", headers=headers_b).status_code == 404


def test_delete_planning_or_unproceeded_trip(client_with_users) -> None:
    """Users can delete planning/unproceeded trips; other users get 404."""
    client, headers_a, headers_b = client_with_users

    draft_trip = client.post(
        "/api/trips",
        headers=headers_a,
        json={"destination": "Goa", "duration_days": 3},
    ).json()
    draft_id = draft_trip["id"]
    assert draft_trip["status"] == "planning"

    # User B cannot delete User A's trip
    assert client.delete(f"/api/trips/{draft_id}", headers=headers_b).status_code == 404

    # User A deletes the planning trip cleanly
    del_res = client.delete(f"/api/trips/{draft_id}", headers=headers_a)
    assert del_res.status_code == 200
    assert client.get(f"/api/trips/{draft_id}", headers=headers_a).status_code == 404


def test_delete_unwanted_itinerary_version_promotes_previous_or_resets(
    client_with_users,
) -> None:
    """Deleting an active itinerary promotes the previous version or clears active_itinerary."""
    client, headers_a, headers_b = client_with_users

    trip = client.post(
        "/api/trips",
        headers=headers_a,
        json={"destination": "Kerala", "duration_days": 3},
    ).json()
    trip_id = trip["id"]

    with patch(
        "backend.ai.itinerary_generator.generate_travel_reply",
        return_value=_fake_llama_itinerary_json(),
    ):
        v1 = client.post(f"/api/trips/{trip_id}/generate-itinerary", headers=headers_a).json()

    v1_id = v1["active_itinerary"]["id"]
    days = v1["active_itinerary"]["day_plans"]
    v2 = client.put(
        f"/api/trips/{trip_id}/itineraries/active",
        headers=headers_a,
        json={"day_plans": days},
    ).json()
    v2_id = v2["active_itinerary"]["id"]
    assert v2["active_itinerary"]["version"] == 2

    # User B cannot delete User A's itinerary
    assert (
        client.delete(f"/api/trips/{trip_id}/itineraries/{v2_id}", headers=headers_b).status_code
        == 404
    )

    # Deleting active v2 promotes v1 back to active
    after_del_v2 = client.delete(
        f"/api/trips/{trip_id}/itineraries/{v2_id}",
        headers=headers_a,
    ).json()
    assert after_del_v2["active_itinerary"]["id"] == v1_id
    assert after_del_v2["active_itinerary"]["version"] == 1

    # Deleting remaining v1 leaves active_itinerary None and stage reset for regeneration
    after_del_v1 = client.delete(
        f"/api/trips/{trip_id}/itineraries/{v1_id}",
        headers=headers_a,
    ).json()
    assert after_del_v1["active_itinerary"] is None
    assert after_del_v1["planning_stage"] == "day_wise_itinerary_generation"
