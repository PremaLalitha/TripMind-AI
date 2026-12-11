"""Pydantic schemas for Ollama status and Phase 6 Llama probe endpoints."""

from pydantic import BaseModel, Field


class OllamaStatusResponse(BaseModel):
    """Status report for the local Ollama runtime and configured Llama model."""

    reachable: bool
    base_url: str
    configured_model: str
    model_available: bool
    available_models: list[str]
    error: str | None = None


class AIProbeRequest(BaseModel):
    """Prompt payload to verify travel-domain validation + local Llama generation."""

    message: str = Field(..., min_length=1, max_length=2000)


class AIProbeResponse(BaseModel):
    """Response from the Phase 6 travel-validated Llama probe."""

    is_travel_domain: bool
    validation_reason: str
    model: str | None = None
    reply: str
    cost_disclaimer: str = (
        "Note: Any travel costs mentioned by the assistant are estimates only, "
        "not verified live booking prices."
    )
