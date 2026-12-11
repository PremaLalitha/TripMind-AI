"""Trip Planning, Versioned Itinerary, and Discovery API router (Modules 4 & 5)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.ai.travel_tools import get_discovery_catalog
from backend.config import Settings, get_settings
from backend.database import get_db
from backend.models import User
from backend.schemas.auth import MessageResponse
from backend.schemas.trip import (
    GenerateItineraryRequest,
    ItineraryEditRequest,
    ItineraryResponse,
    RegenerateDayRequest,
    StageActionRequest,
    TripCreate,
    TripResponse,
    TripUpdate,
)
from backend.services.auth_service import get_current_user
from backend.services.trip_service import (
    apply_stage_action,
    approve_active_itinerary,
    create_trip,
    create_trip_from_conversation,
    delete_itinerary_version,
    delete_trip,
    generate_trip_itinerary,
    get_trip,
    list_itinerary_versions,
    list_trips,
    mark_trip_completed,
    regenerate_single_day,
    save_edited_itinerary,
    update_trip,
)

router = APIRouter(prefix="/api/trips", tags=["Trips & Itineraries"])


@router.get(
    "/discover/destinations",
    summary="List destinations with OpenStreetMap coordinates for discovery",
)
def discover_destinations(_current_user: User = Depends(get_current_user)) -> list[dict]:
    """Return destination metadata and map coordinates for Destination Discovery."""
    return get_discovery_catalog()


@router.post(
    "",
    response_model=TripResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new trip plan",
)
def create_new_trip(
    payload: TripCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Create a trip owned by the authenticated user."""
    return create_trip(db, current_user, payload)


@router.post(
    "/from-conversation/{conversation_id}",
    response_model=TripResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a trip from a stateful chat conversation",
)
def create_from_chat(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Convert collected conversation requirements into a Trip record."""
    return create_trip_from_conversation(db, current_user, conversation_id)


@router.get(
    "",
    response_model=list[TripResponse],
    summary="List all trips for the authenticated user",
)
def get_user_trips(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TripResponse]:
    """List the current user's planned, approved, and completed trips."""
    return list_trips(db, current_user)


@router.get(
    "/{trip_id}",
    response_model=TripResponse,
    summary="Get trip details and active itinerary",
)
def read_trip(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Return trip details and active itinerary for the authenticated owner."""
    return get_trip(db, current_user, trip_id)


@router.patch(
    "/{trip_id}",
    response_model=TripResponse,
    summary="Update trip requirements or budget",
)
def patch_trip(
    trip_id: int,
    payload: TripUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Update editable fields on the user's trip."""
    return update_trip(db, current_user, trip_id, payload)


@router.post(
    "/{trip_id}/stage",
    response_model=TripResponse,
    summary="Advance, accept, reject, or set planning stage",
)
def update_planning_stage(
    trip_id: int,
    payload: StageActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Transition the trip across the 9-stage planning pipeline."""
    return apply_stage_action(db, current_user, trip_id, payload)


@router.post(
    "/{trip_id}/generate-itinerary",
    response_model=TripResponse,
    summary="Generate a day-wise itinerary using Llama",
)
def generate_itinerary(
    trip_id: int,
    payload: GenerateItineraryRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TripResponse:
    """Generate a new versioned itinerary using local Llama via Ollama."""
    note = payload.feedback_note if payload else None
    override_memories = payload.override_memories if payload else False
    ignored_ids = payload.ignored_memory_ids if payload else []
    return generate_trip_itinerary(
        db,
        current_user,
        trip_id,
        note,
        settings,
        override_memories=override_memories,
        ignored_memory_ids=ignored_ids,
    )


@router.get(
    "/{trip_id}/itineraries",
    response_model=list[ItineraryResponse],
    summary="List all saved itinerary versions for a trip",
)
def get_itinerary_versions(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ItineraryResponse]:
    """Return version history of all itineraries generated or edited for this trip."""
    return list_itinerary_versions(db, current_user, trip_id)


@router.put(
    "/{trip_id}/itineraries/active",
    response_model=TripResponse,
    summary="Save manual itinerary edits as a new version",
)
def edit_active_itinerary(
    trip_id: int,
    payload: ItineraryEditRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Save modified destinations, activities, or budgets as a new version."""
    return save_edited_itinerary(db, current_user, trip_id, payload)


@router.post(
    "/{trip_id}/itineraries/regenerate-day",
    response_model=TripResponse,
    summary="Regenerate a single day using Llama and save a new version",
)
def regenerate_day(
    trip_id: int,
    payload: RegenerateDayRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TripResponse:
    """Regenerate one specific day in the active itinerary and track a new version."""
    return regenerate_single_day(
        db,
        current_user,
        trip_id,
        payload.day_number,
        payload.instruction,
        settings,
    )


@router.post(
    "/{trip_id}/itineraries/approve",
    response_model=TripResponse,
    summary="Approve the active itinerary",
)
def approve_itinerary(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Approve the active itinerary and advance the trip to final approval."""
    return approve_active_itinerary(db, current_user, trip_id)


@router.post(
    "/{trip_id}/complete",
    response_model=TripResponse,
    summary="Mark a trip as completed",
)
def complete_trip(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Mark a trip completed so post-trip feedback can be submitted."""
    return mark_trip_completed(db, current_user, trip_id)


@router.delete(
    "/{trip_id}/itineraries/{itinerary_id}",
    response_model=TripResponse,
    summary="Delete a specific itinerary version",
)
def remove_itinerary_version(
    trip_id: int,
    itinerary_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TripResponse:
    """Delete an unwanted itinerary version and return the updated trip."""
    return delete_itinerary_version(db, current_user, trip_id, itinerary_id)


@router.delete(
    "/{trip_id}",
    response_model=MessageResponse,
    summary="Delete a trip (including planning or unproceeded trips)",
)
def remove_trip(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete an owned trip and its associated itineraries/feedback."""
    delete_trip(db, current_user, trip_id)
    return MessageResponse(message="Trip deleted.")
