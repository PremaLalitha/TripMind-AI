"""Automated tests for Phase 6: Ollama client, travel-domain validation, and /api/ai routes."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.ai.ollama_client import OllamaServiceError, check_ollama_status, extract_json_object
from backend.config import Settings
from backend.database import get_db, init_db
from backend.main import create_app
from backend.services.domain_validator import validate_travel_domain


@pytest.fixture()
def auth_client(tmp_path: Path):
    """Return a TestClient with an isolated DB and an authenticated user's headers."""
    db_file = tmp_path / "test_phase6.db"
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
        reg = client.post(
            "/api/auth/register",
            json={"email": "llama@example.com", "username": "llama_user", "password": "Password123!"},
        )
        token = reg.json()["access_token"]
        yield client, {"Authorization": f"Bearer {token}"}

    test_app.dependency_overrides.clear()
    test_engine.dispose()


def test_domain_validator_accepts_travel_and_blocks_non_travel() -> None:
    """Backend domain validator must accept travel queries and reject unrelated ones."""
    assert validate_travel_domain("I want to visit Kerala for 4 days").is_travel_domain is True
    assert validate_travel_domain("What should I pack for Munnar weather?").is_travel_domain is True
    assert validate_travel_domain("Chennai", has_active_travel_context=True).is_travel_domain is True

    non_travel_python = validate_travel_domain("Write a Python script to invert a binary tree")
    assert non_travel_python.is_travel_domain is False
    assert non_travel_python.redirect_message is not None

    non_travel_math = validate_travel_domain("Solve the quadratic equation x^2 + 5x + 6 = 0")
    assert non_travel_math.is_travel_domain is False


def test_check_ollama_status_reachable_and_unreachable() -> None:
    """check_ollama_status handles both running Ollama and offline errors cleanly."""
    cfg = Settings(ollama_base_url="http://localhost:11434", ollama_model="llama3.2")

    mock_response = MagicMock()
    mock_response.json.return_value = {"models": [{"name": "llama3.2:latest"}, {"name": "gemma:2b"}]}
    mock_response.raise_for_status.return_value = None

    with patch("backend.ai.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_response
        status_ok = check_ollama_status(cfg)

    assert status_ok["reachable"] is True
    assert status_ok["model_available"] is True
    assert "llama3.2:latest" in status_ok["available_models"]

    with patch("backend.ai.ollama_client.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.get.side_effect = httpx.ConnectError(
            "Connection refused"
        )
        status_down = check_ollama_status(cfg)

    assert status_down["reachable"] is False
    assert status_down["model_available"] is False
    assert status_down["error"] is not None


def test_extract_json_object_parses_fenced_json() -> None:
    """extract_json_object parses JSON from markdown code fences."""
    raw = 'Here is the plan:\n```json\n{"destination": "Ooty", "days": 3}\n```'
    parsed = extract_json_object(raw)
    assert parsed == {"destination": "Ooty", "days": 3}


def test_ai_probe_requires_auth_and_blocks_off_topic_without_calling_llm(auth_client) -> None:
    """Off-topic prompts must be blocked in Python without invoking Ollama."""
    client, headers = auth_client

    assert client.post("/api/ai/probe", json={"message": "Plan a Kerala trip"}).status_code == 401

    with patch("backend.routers.ai.generate_travel_reply") as mock_llm:
        res = client.post(
            "/api/ai/probe",
            headers=headers,
            json={"message": "Debug my SQL query and Python code"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["is_travel_domain"] is False
        assert body["model"] is None
        mock_llm.assert_not_called()


def test_ai_probe_calls_llama_for_travel_query_and_handles_ollama_errors(auth_client) -> None:
    """Travel queries invoke Llama and surface 503 if Ollama is unreachable."""
    client, headers = auth_client

    with patch("backend.ai.ollama_client.get_chat_model") as mock_get_model:
        mock_model = MagicMock()
        mock_model.invoke.return_value = SimpleNamespace(
            content="Great! Where will you be travelling from to Kerala?"
        )
        mock_get_model.return_value = mock_model

        res = client.post(
            "/api/ai/probe",
            headers=headers,
            json={"message": "I want to visit Kerala."},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["is_travel_domain"] is True
        assert data["model"] == "llama3.2"
        assert "Kerala" in data["reply"]
        assert "estimates only" in data["cost_disclaimer"]

    with patch(
        "backend.routers.ai.generate_travel_reply",
        side_effect=OllamaServiceError("Ollama offline"),
    ):
        err_res = client.post(
            "/api/ai/probe",
            headers=headers,
            json={"message": "Plan a 3 day Ooty trip"},
        )
        assert err_res.status_code == 503
