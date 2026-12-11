"""AI integration router (Phase 6): Ollama health check and Llama probe."""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.ai.ollama_client import (
    OllamaServiceError,
    check_ollama_status,
    generate_travel_reply,
)
from backend.config import Settings, get_settings
from backend.models import User
from backend.schemas.ai import AIProbeRequest, AIProbeResponse, OllamaStatusResponse
from backend.services.auth_service import get_current_user
from backend.services.domain_validator import validate_travel_domain

router = APIRouter(prefix="/api/ai", tags=["AI & Ollama"])


@router.get(
    "/status",
    response_model=OllamaStatusResponse,
    summary="Check local Ollama server and Llama model availability",
)
def get_ollama_status(settings: Settings = Depends(get_settings)) -> OllamaStatusResponse:
    """Verify whether Ollama is running and the configured Llama model is available."""
    return OllamaStatusResponse(**check_ollama_status(settings))


@router.post(
    "/probe",
    response_model=AIProbeResponse,
    summary="Test travel-domain validation and local Llama response",
)
def probe_llama(
    payload: AIProbeRequest,
    _current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> AIProbeResponse:
    """Validate travel domain in Python, then invoke local Llama via Ollama."""
    validation = validate_travel_domain(payload.message)
    if not validation.is_travel_domain:
        return AIProbeResponse(
            is_travel_domain=False,
            validation_reason=validation.reason,
            model=None,
            reply=validation.redirect_message or "Please ask a travel-related question.",
        )

    try:
        result = generate_travel_reply(
            messages=[{"role": "user", "content": payload.message}],
            settings=settings,
        )
    except OllamaServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return AIProbeResponse(
        is_travel_domain=True,
        validation_reason=validation.reason,
        model=result["model"],
        reply=result["content"],
    )
