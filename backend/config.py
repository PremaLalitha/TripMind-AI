"""Application configuration loaded from environment variables and `.env`."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized application settings validated by Pydantic."""

    app_name: str = "AI Travel Sidekick"
    app_version: str = "0.2.0"
    app_env: str = "development"
    debug: bool = True

    # Database
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'travel_sidekick.db').as_posix()}"

    # Security / JWT Authentication (used starting in Phase 4)
    secret_key: str = "replace-with-a-long-random-secret-key"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Local Llama LLM via Ollama (used starting in Phase 6)
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # CORS origins for local frontend development
    cors_origins: list[str] = [
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "null",
    ]

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so `.env` is parsed once."""
    return Settings()
