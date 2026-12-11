"""Automated tests for Phase 7: LangGraph travel assistant workflow & stateful chat API."""

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.ai.travel_graph import (
    compute_missing_requirements,
    extract_requirements_from_text,
)
from backend.database import get_db, init_db
from backend.main import create_app


@pytest.fixture()
def client_with_users(tmp_path: Path):
    """Provide an isolated DB and two authenticated users for chat & isolation tests."""
    db_file = tmp_path / "test_phase7.db"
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
            json={"email": "a7@example.com", "username": "user_a7", "password": "Password123!"},
        ).json()
        user_b = client.post(
            "/api/auth/register",
            json={"email": "b7@example.com", "username": "user_b7", "password": "Password123!"},
        ).json()
        yield (
            client,
            {"Authorization": f"Bearer {user_a['access_token']}"},
            {"Authorization": f"Bearer {user_b['access_token']}"},
        )

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_deterministic_requirement_extraction() -> None:
    """Verify multi-turn extraction captures destination, origin, word durations, and budget."""
    state1 = extract_requirements_from_text("I want to visit Kerala.", {})
    assert state1["destination"] == "Kerala"

    state2 = extract_requirements_from_text("Chennai.", state1, last_asked_field="origin")
    assert state2["destination"] == "Kerala"
    assert state2["origin"] == "Chennai"

    state3 = extract_requirements_from_text("Four days.", state2, last_asked_field="duration_days")
    assert state3["duration_days"] == 4

    state4 = extract_requirements_from_text(
        "Around 20000 for 2 people interested in nature and backwaters by train.",
        state3,
        last_asked_field="budget_amount",
    )
    assert state4["budget_amount"] == 20000.0
    assert state4["travellers_count"] == 2
    assert "nature" in state4["interests"]
    assert state4["transport_preference"] == "train"
    assert compute_missing_requirements(state4) == []


def test_multi_turn_langgraph_conversation_maintains_state_and_avoids_repeats(
    client_with_users,
) -> None:
    """Simulate Module 3 example (Kerala -> Chennai -> Four days) via API + LangGraph."""
    client, headers_a, _headers_b = client_with_users

    conv_res = client.post(
        "/api/chat/conversations",
        headers=headers_a,
        json={"title": "New Travel Chat"},
    )
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["id"]

    captured_prompts: list[str] = []

    def fake_reply(messages, system_prompt="", settings=None, temperature=0.25):
        captured_prompts.append(system_prompt)
        if "origin" in system_prompt and "ASK ONLY ONE" not in system_prompt:
            pass
        if "starting city/location" in system_prompt:
            return {"content": "Great! Where will you be travelling from?", "model": "llama3.2"}
        if "number of days" in system_prompt:
            return {"content": "How many days are you planning?", "model": "llama3.2"}
        return {"content": "Got it! What is your approximate total budget?", "model": "llama3.2"}

    with patch("backend.ai.travel_graph.generate_travel_reply", side_effect=fake_reply):
        turn1 = client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_a,
            json={"message": "I want to visit Kerala."},
        )
        assert turn1.status_code == 200
        d1 = turn1.json()
        assert d1["conversation"]["title"] == "Trip to Kerala"
        assert d1["conversation"]["collected_requirements"]["destination"] == "Kerala"
        assert "destination" not in d1["conversation"]["missing_requirements"]
        assert d1["assistant_message"]["metadata_json"]["next_question_field"] == "origin"

        turn2 = client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_a,
            json={"message": "Chennai."},
        )
        assert turn2.status_code == 200
        d2 = turn2.json()
        assert d2["conversation"]["collected_requirements"]["origin"] == "Chennai"
        assert "origin" not in d2["conversation"]["missing_requirements"]
        assert d2["assistant_message"]["metadata_json"]["next_question_field"] == "duration_days"

        turn3 = client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_a,
            json={"message": "Four days."},
        )
        assert turn3.status_code == 200
        d3 = turn3.json()
        assert d3["conversation"]["collected_requirements"]["duration_days"] == 4
        assert "duration_days" not in d3["conversation"]["missing_requirements"]
        assert d3["assistant_message"]["metadata_json"]["next_question_field"] == "budget_amount"

    detail = client.get(f"/api/chat/conversations/{conv_id}", headers=headers_a)
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 6


def test_off_topic_message_blocked_in_workflow_and_user_isolation_enforced(
    client_with_users,
) -> None:
    """Off-topic prompt redirects without LLM call; User B cannot access User A's chat."""
    client, headers_a, headers_b = client_with_users

    conv_id = client.post(
        "/api/chat/conversations",
        headers=headers_a,
        json={"title": "My Kerala Trip"},
    ).json()["id"]

    with patch("backend.ai.travel_graph.generate_travel_reply") as mock_llm:
        off_topic = client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_a,
            json={"message": "Write Python code for merge sort"},
        )
        assert off_topic.status_code == 200
        body = off_topic.json()
        assert body["is_travel_domain"] is False
        assert body["model"] is None
        mock_llm.assert_not_called()

    # User B must receive 404 for User A's conversation
    assert client.get(f"/api/chat/conversations/{conv_id}", headers=headers_b).status_code == 404
    assert (
        client.post(
            f"/api/chat/conversations/{conv_id}/messages",
            headers=headers_b,
            json={"message": "Hello"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/chat/conversations/{conv_id}", headers=headers_b).status_code == 404
