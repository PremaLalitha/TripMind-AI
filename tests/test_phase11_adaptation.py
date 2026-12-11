"""Automated tests for Phase 11: Adaptive Second-Trip Recommendations & Memory Override."""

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
def client(tmp_path: Path):
    """Provide an isolated SQLite DB and an authenticated traveller."""
    db_file = tmp_path / "test_phase11.db"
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
        reg = test_client.post(
            "/api/auth/register",
            json={"email": "adapt@example.com", "username": "adapt_user", "password": "Password123!"},
        ).json()
        yield test_client, {"Authorization": f"Bearer {reg['access_token']}"}

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_adaptive_second_trip_ooty_retrieves_kerala_memory_and_supports_override(
    client,
) -> None:
    """Module 8 Scenario: Kerala Trip 1 -> Feedback -> Memory -> Ooty Trip 2 adaptation & override."""
    test_client, headers = client

    # --- SESSION 1: First trip (Kerala) with no prior travel memories ---
    trip1 = test_client.post(
        "/api/trips",
        headers=headers,
        json={"destination": "Kerala", "origin": "Chennai", "duration_days": 2},
    ).json()

    captured_prompts_trip1: list[str] = []

    def fake_itinerary_llm(messages, system_prompt="", settings=None, temperature=0.2, json_mode=False):
        prompt_text = messages[-1]["content"]
        captured_prompts_trip1.append(prompt_text)
        return {
            "content": json.dumps(
                {
                    "title": "2-Day Adapted Plan",
                    "summary": "Trip plan tailored to traveller state.",
                    "rationale": (
                        "Adapted for relaxed pace with fewer destinations and nature focus based on your previous Kerala trip."
                        if "likes nature destinations" in prompt_text
                        else "Baseline Kerala plan based on initial trip requirements."
                    ),
                    "day_plans": [
                        {
                            "day_number": 1,
                            "destination": "Main Base",
                            "places_to_visit": ["Botanical Garden"],
                            "activities": ["Nature walk"],
                            "approx_travel_time": "1 hour",
                            "estimated_expenses": 3000,
                            "rest_periods": "Afternoon rest",
                        },
                        {
                            "day_number": 2,
                            "destination": "Main Base",
                            "places_to_visit": ["Lake Viewpoint"],
                            "activities": ["Quiet boat ride"],
                            "approx_travel_time": "45 mins",
                            "estimated_expenses": 3000,
                            "rest_periods": "Early evening rest",
                        },
                    ],
                }
            ),
            "model": "llama3.2",
        }

    with patch("backend.ai.itinerary_generator.generate_travel_reply", side_effect=fake_itinerary_llm):
        t1_gen = test_client.post(
            f"/api/trips/{trip1['id']}/generate-itinerary",
            headers=headers,
        ).json()
    assert "None yet" in captured_prompts_trip1[0]
    assert "Baseline" in t1_gen["active_itinerary"]["rationale"]

    # Complete Trip 1 and submit Kerala post-trip feedback
    test_client.post(f"/api/trips/{trip1['id']}/complete", headers=headers)
    test_client.post(
        "/api/feedback",
        headers=headers,
        json={
            "trip_id": trip1["id"],
            "overall_rating": 4,
            "enjoyed_places": ["Munnar tea gardens", "Nature trails"],
            "disliked_activities": ["Long bus transfer"],
            "journey_tiring": True,
            "itinerary_too_busy": True,
            "budget_realistic": True,
            "accommodation_satisfactory": True,
            "preferred_changes": "Relaxed itinerary with fewer destinations",
        },
    )

    # --- SESSION 2: Second trip (Ooty) retrieves Kerala memories in chat ---
    conv = test_client.post(
        "/api/chat/conversations",
        headers=headers,
        json={"title": "New Travel Chat"},
    ).json()

    captured_chat_prompts: list[str] = []

    def fake_chat_llm(messages, system_prompt="", settings=None, temperature=0.25, json_mode=False):
        captured_chat_prompts.append(system_prompt)
        return {
            "content": (
                "During your previous Kerala trip, you liked nature destinations and found "
                "long journeys tiring. Would you prefer a relaxed Ooty itinerary with fewer "
                "destinations this time? Where are you travelling from?"
            ),
            "model": "llama3.2",
        }

    with patch("backend.ai.travel_graph.generate_travel_reply", side_effect=fake_chat_llm):
        turn1 = test_client.post(
            f"/api/chat/conversations/{conv['id']}/messages",
            headers=headers,
            json={"message": "I want to visit Ooty."},
        ).json()

    assert "Kerala" in captured_chat_prompts[0]
    assert "likes nature destinations" in captured_chat_prompts[0]
    assert "Kerala" in turn1["assistant_message"]["content"]
    assert turn1["conversation"]["collected_requirements"]["_memory_acknowledged"] is True

    # User can override preferences in conversation
    with patch("backend.ai.travel_graph.generate_travel_reply", side_effect=fake_chat_llm):
        turn2 = test_client.post(
            f"/api/chat/conversations/{conv['id']}/messages",
            headers=headers,
            json={"message": "Actually ignore old preferences, this time I want a fast-paced trip."},
        ).json()
    assert "preference_override" in turn2["conversation"]["collected_requirements"]

    # --- SESSION 2 ITINERARY: Adapted vs Overridden ---
    trip2 = test_client.post(
        "/api/trips",
        headers=headers,
        json={"destination": "Ooty", "origin": "Chennai", "duration_days": 2},
    ).json()

    captured_prompts_trip2: list[str] = []

    def capture_trip2_llm(messages, system_prompt="", settings=None, temperature=0.2, json_mode=False):
        captured_prompts_trip2.append(messages[-1]["content"])
        return fake_itinerary_llm(messages, system_prompt, settings, temperature, json_mode)

    with patch("backend.ai.itinerary_generator.generate_travel_reply", side_effect=capture_trip2_llm):
        # Normal adaptive generation includes Kerala memories
        adapted = test_client.post(
            f"/api/trips/{trip2['id']}/generate-itinerary",
            headers=headers,
            json={"override_memories": False},
        ).json()
        # Overridden generation ignores old memories
        overridden = test_client.post(
            f"/api/trips/{trip2['id']}/generate-itinerary",
            headers=headers,
            json={"override_memories": True},
        ).json()

    assert "likes nature destinations" in captured_prompts_trip2[0]
    assert "learned from Kerala" in captured_prompts_trip2[0]
    assert "Kerala" in adapted["active_itinerary"]["rationale"]

    assert "None yet" in captured_prompts_trip2[1]
    assert "Baseline" in overridden["active_itinerary"]["rationale"]

    # Dashboard shows both trips for before/after comparison
    dash = test_client.get("/api/memories/dashboard", headers=headers).json()
    assert len(dash["adaptation_comparisons"]) == 2
