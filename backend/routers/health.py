"""Health-check router to verify the backend API, config, and SQLite database."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database import get_db

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", summary="Check backend service health")
def health_check(
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict:
    """Return service status, database connectivity, and current UTC timestamp."""
    db.execute(text("SELECT 1"))
    return {
        "status": "healthy",
        "database": "connected",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "ollama_model": settings.ollama_model,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
