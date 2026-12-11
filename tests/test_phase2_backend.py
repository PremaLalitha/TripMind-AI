"""Automated tests for Phase 2: FastAPI backend setup and health endpoints."""

from fastapi.testclient import TestClient

from backend.config import Settings, get_settings
from backend.main import app

client = TestClient(app)


def test_settings_loaded() -> None:
    """Verify application settings load properly with expected defaults."""
    settings = get_settings()
    assert isinstance(settings, Settings)
    assert settings.app_name == "AI Travel Sidekick"
    assert settings.algorithm == "HS256"
    assert "sqlite:///" in settings.database_url


def test_root_endpoint() -> None:
    """Verify GET / returns welcome metadata and documentation links."""
    response = client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert data["message"] == "Welcome to AI Travel Sidekick API"
    assert data["docs_url"] == "/docs"
    assert data["health_url"] == "/api/health"


def test_health_endpoint() -> None:
    """Verify GET /api/health returns healthy status and environment info."""
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "AI Travel Sidekick"
    assert data["environment"] in {"development", "production", "test"}
    assert "timestamp_utc" in data


def test_openapi_docs_available() -> None:
    """Verify Swagger UI docs endpoint is accessible."""
    response = client.get("/docs")
    assert response.status_code == 200
    assert "Swagger UI" in response.text
