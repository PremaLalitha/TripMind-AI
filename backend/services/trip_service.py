"""Trip planning and versioned itinerary management service (Modules 4 & 5)."""

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.ai.itinerary_generator import (
    ESTIMATED_COST_DISCLAIMER,
    generate_itinerary_with_llama,
    regenerate_day_with_llama,
)
from backend.ai.ollama_client import OllamaServiceError
from backend.ai.travel_tools import get_destination_coordinates
from backend.config import Settings
from backend.models import Conversation, Itinerary, TravellerProfile, Trip, User
from backend.schemas.trip import (
    PLANNING_STAGES,
    ItineraryEditRequest,
    ItineraryResponse,
    StageActionRequest,
    TripCreate,
    TripResponse,
    TripUpdate,
)
from backend.services.memory_service import get_active_memory_context


def _get_owned_trip(db: Session, user: User, trip_id: int) -> Trip:
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.user_id == user.id).first()
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found.",
        )
    return trip


def _get_active_itinerary_row(db: Session, trip_id: int) -> Itinerary | None:
    return (
        db.query(Itinerary)
        .filter(Itinerary.trip_id == trip_id, Itinerary.is_active_version.is_(True))
        .order_by(Itinerary.version.desc())
        .first()
    )


def _serialize_trip(db: Session, trip: Trip) -> TripResponse:
    active = _get_active_itinerary_row(db, trip.id)
    return TripResponse(
        id=trip.id,
        user_id=trip.user_id,
        title=trip.title,
        destination=trip.destination,
        origin=trip.origin,
        start_date=trip.start_date,
        end_date=trip.end_date,
        duration_days=trip.duration_days,
        travellers_count=trip.travellers_count,
        budget_amount=trip.budget_amount,
        currency=trip.currency,
        interests=trip.interests or [],
        transport_preference=trip.transport_preference,
        accommodation_preference=trip.accommodation_preference,
        planning_stage=trip.planning_stage,
        status=trip.status,
        active_itinerary=ItineraryResponse.model_validate(active) if active else None,
        coordinates=get_destination_coordinates(trip.destination),
        created_at=trip.created_at,
        updated_at=trip.updated_at,
    )


def _load_profile_and_memories(db: Session, user: User) -> tuple[dict, list[dict]]:
    profile = db.query(TravellerProfile).filter(TravellerProfile.user_id == user.id).first()
    profile_ctx = (
        {
            "full_name": profile.full_name,
            "starting_location": profile.starting_location,
            "preferred_interests": profile.preferred_interests,
            "preferred_pace": profile.preferred_pace,
            "budget_preference": profile.budget_preference,
            "accommodation_preference": profile.accommodation_preference,
            "transport_preference": profile.transport_preference,
        }
        if profile
        else {}
    )
    memory_list = get_active_memory_context(db, user)
    return profile_ctx, memory_list


def create_trip(db: Session, user: User, payload: TripCreate) -> TripResponse:
    """Create a new trip record owned by the authenticated user."""
    title = (payload.title or f"{payload.duration_days}-Day {payload.destination.strip()} Trip").strip()
    trip = Trip(
        user_id=user.id,
        title=title,
        destination=payload.destination.strip(),
        origin=payload.origin.strip() if payload.origin else None,
        start_date=payload.start_date,
        end_date=payload.end_date,
        duration_days=payload.duration_days,
        travellers_count=payload.travellers_count,
        budget_amount=payload.budget_amount,
        currency=payload.currency,
        interests=[i.strip() for i in payload.interests if i and i.strip()],
        transport_preference=payload.transport_preference,
        accommodation_preference=payload.accommodation_preference,
        planning_stage="destination_understanding",
        status="planning",
    )
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def create_trip_from_conversation(
    db: Session,
    user: User,
    conversation_id: int,
) -> TripResponse:
    """Convert a stateful chat conversation's collected requirements into a Trip."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    reqs = conv.collected_requirements or {}
    destination = reqs.get("destination")
    if not destination:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation does not have a destination yet.",
        )

    duration_days = int(reqs.get("duration_days") or 3)
    trip_create = TripCreate(
        title=f"{duration_days}-Day {destination} Trip",
        destination=destination,
        origin=reqs.get("origin"),
        duration_days=duration_days,
        travellers_count=int(reqs.get("travellers_count") or 1),
        budget_amount=float(reqs["budget_amount"]) if reqs.get("budget_amount") else None,
        interests=list(reqs.get("interests") or []),
        transport_preference=reqs.get("transport_preference"),
        accommodation_preference=reqs.get("accommodation_preference"),
    )
    created = create_trip(db, user, trip_create)
    conv.trip_id = created.id
    db.commit()
    return created


def list_trips(db: Session, user: User) -> list[TripResponse]:
    """List all trips owned by the authenticated user (newest first)."""
    trips = (
        db.query(Trip)
        .filter(Trip.user_id == user.id)
        .order_by(Trip.updated_at.desc(), Trip.id.desc())
        .all()
    )
    return [_serialize_trip(db, t) for t in trips]


def get_trip(db: Session, user: User, trip_id: int) -> TripResponse:
    """Fetch a single trip owned by the authenticated user."""
    trip = _get_owned_trip(db, user, trip_id)
    return _serialize_trip(db, trip)


def update_trip(db: Session, user: User, trip_id: int, payload: TripUpdate) -> TripResponse:
    """Update trip requirements or budget."""
    trip = _get_owned_trip(db, user, trip_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(trip, field, value)
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def apply_stage_action(
    db: Session,
    user: User,
    trip_id: int,
    payload: StageActionRequest,
) -> TripResponse:
    """Advance, set, accept, or reject a Module 4 planning stage."""
    trip = _get_owned_trip(db, user, trip_id)
    current_idx = (
        PLANNING_STAGES.index(trip.planning_stage)
        if trip.planning_stage in PLANNING_STAGES
        else 0
    )

    if payload.action == "set_stage":
        if not payload.target_stage:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="target_stage is required when action is 'set_stage'.",
            )
        trip.planning_stage = payload.target_stage
    elif payload.action in ("advance", "accept"):
        next_idx = min(current_idx + 1, len(PLANNING_STAGES) - 1)
        trip.planning_stage = PLANNING_STAGES[next_idx]
        if trip.planning_stage == "final_itinerary_approval":
            active = _get_active_itinerary_row(db, trip.id)
            if active:
                active.is_approved = True
                trip.status = "approved"
    elif payload.action in ("reject", "request_alternatives"):
        # Return to attraction/review stage so alternatives can be generated
        trip.planning_stage = "user_review_and_modifications"
        active = _get_active_itinerary_row(db, trip.id)
        if active:
            active.is_approved = False
        if trip.status == "approved":
            trip.status = "planning"

    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def _next_itinerary_version(db: Session, trip_id: int) -> int:
    max_version = (
        db.query(func.max(Itinerary.version))
        .filter(Itinerary.trip_id == trip_id)
        .scalar()
    )
    return (max_version or 0) + 1


def _deactivate_existing_itineraries(db: Session, trip_id: int) -> None:
    db.query(Itinerary).filter(Itinerary.trip_id == trip_id).update(
        {"is_active_version": False, "is_approved": False}
    )


def generate_trip_itinerary(
    db: Session,
    user: User,
    trip_id: int,
    feedback_note: str | None,
    settings: Settings,
    override_memories: bool = False,
    ignored_memory_ids: list[int] | None = None,
) -> TripResponse:
    """Generate a new versioned day-wise itinerary using local Llama."""
    trip = _get_owned_trip(db, user, trip_id)
    profile_ctx, memory_list = _load_profile_and_memories(db, user)

    if override_memories:
        memory_list = []
    elif ignored_memory_ids:
        ignored = set(ignored_memory_ids)
        memory_list = [m for m in memory_list if m.get("id") not in ignored]

    trip_ctx = {
        "destination": trip.destination,
        "origin": trip.origin,
        "duration_days": trip.duration_days or 3,
        "travellers_count": trip.travellers_count,
        "budget_amount": trip.budget_amount,
        "currency": trip.currency,
        "interests": trip.interests or [],
        "transport_preference": trip.transport_preference,
        "accommodation_preference": trip.accommodation_preference,
    }

    try:
        generated = generate_itinerary_with_llama(
            trip_context=trip_ctx,
            profile_context=profile_ctx,
            active_memories=memory_list,
            feedback_note=feedback_note,
            settings=settings,
        )
    except OllamaServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    new_version = _next_itinerary_version(db, trip.id)
    _deactivate_existing_itineraries(db, trip.id)

    itinerary = Itinerary(
        trip_id=trip.id,
        version=new_version,
        title=generated["title"],
        summary=generated["summary"],
        total_estimated_cost=generated["total_estimated_cost"],
        cost_notes=generated["cost_notes"],
        day_plans=generated["day_plans"],
        rationale=generated["rationale"],
        is_approved=False,
        is_active_version=True,
    )
    db.add(itinerary)
    trip.planning_stage = "user_review_and_modifications"
    if trip.status == "approved":
        trip.status = "planning"
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def list_itinerary_versions(db: Session, user: User, trip_id: int) -> list[ItineraryResponse]:
    """Return all saved itinerary versions for a trip (newest version first)."""
    trip = _get_owned_trip(db, user, trip_id)
    rows = (
        db.query(Itinerary)
        .filter(Itinerary.trip_id == trip.id)
        .order_by(Itinerary.version.desc())
        .all()
    )
    return [ItineraryResponse.model_validate(r) for r in rows]


def save_edited_itinerary(
    db: Session,
    user: User,
    trip_id: int,
    payload: ItineraryEditRequest,
) -> TripResponse:
    """Save manual day-plan edits as a new tracked itinerary version."""
    trip = _get_owned_trip(db, user, trip_id)
    active = _get_active_itinerary_row(db, trip.id)

    renumbered_days = []
    for idx, day in enumerate(payload.day_plans, start=1):
        day_dict = day.model_dump()
        day_dict["day_number"] = idx
        renumbered_days.append(day_dict)

    total_cost = round(sum(d["estimated_expenses"] for d in renumbered_days), 2)
    if payload.budget_amount is not None:
        trip.budget_amount = payload.budget_amount
    trip.duration_days = len(renumbered_days)

    new_version = _next_itinerary_version(db, trip.id)
    _deactivate_existing_itineraries(db, trip.id)

    new_itinerary = Itinerary(
        trip_id=trip.id,
        version=new_version,
        title=payload.title or (active.title if active else f"{trip.destination} Itinerary"),
        summary=payload.summary if payload.summary is not None else (active.summary if active else None),
        total_estimated_cost=total_cost,
        cost_notes=active.cost_notes if active else ESTIMATED_COST_DISCLAIMER,
        day_plans=renumbered_days,
        rationale=payload.rationale if payload.rationale is not None else (active.rationale if active else None),
        is_approved=False,
        is_active_version=True,
    )
    db.add(new_itinerary)
    trip.planning_stage = "user_review_and_modifications"
    if trip.status == "approved":
        trip.status = "planning"
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def regenerate_single_day(
    db: Session,
    user: User,
    trip_id: int,
    day_number: int,
    instruction: str,
    settings: Settings,
) -> TripResponse:
    """Regenerate one day via Llama and save the result as a new itinerary version."""
    trip = _get_owned_trip(db, user, trip_id)
    active = _get_active_itinerary_row(db, trip.id)
    if active is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active itinerary exists yet. Generate an itinerary first.",
        )

    day_plans = list(active.day_plans or [])
    target_idx = next(
        (idx for idx, d in enumerate(day_plans) if d.get("day_number") == day_number),
        None,
    )
    if target_idx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Day {day_number} was not found in the active itinerary.",
        )

    _profile_ctx, memory_list = _load_profile_and_memories(db, user)
    trip_ctx = {"destination": trip.destination, "currency": trip.currency}

    try:
        regenerated = regenerate_day_with_llama(
            trip_context=trip_ctx,
            existing_day_plans=day_plans,
            target_day_number=day_number,
            instruction=instruction,
            active_memories=memory_list,
            settings=settings,
        )
    except OllamaServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    updated_days = list(day_plans)
    updated_days[target_idx] = regenerated["day_plan"]
    total_cost = round(sum(float(d.get("estimated_expenses", 0.0)) for d in updated_days), 2)

    new_version = _next_itinerary_version(db, trip.id)
    _deactivate_existing_itineraries(db, trip.id)

    new_itinerary = Itinerary(
        trip_id=trip.id,
        version=new_version,
        title=active.title,
        summary=active.summary,
        total_estimated_cost=total_cost,
        cost_notes=active.cost_notes or ESTIMATED_COST_DISCLAIMER,
        day_plans=updated_days,
        rationale=f"{active.rationale or ''} | Day {day_number} regenerated: {instruction}".strip(" |"),
        is_approved=False,
        is_active_version=True,
    )
    db.add(new_itinerary)
    trip.planning_stage = "user_review_and_modifications"
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def approve_active_itinerary(db: Session, user: User, trip_id: int) -> TripResponse:
    """Approve the active itinerary version and mark trip stage as final approval."""
    trip = _get_owned_trip(db, user, trip_id)
    active = _get_active_itinerary_row(db, trip.id)
    if active is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Generate an itinerary before approving.",
        )

    active.is_approved = True
    trip.planning_stage = "final_itinerary_approval"
    trip.status = "approved"
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def mark_trip_completed(db: Session, user: User, trip_id: int) -> TripResponse:
    """Mark a trip as completed so post-trip feedback can be collected (Module 6)."""
    trip = _get_owned_trip(db, user, trip_id)
    trip.status = "completed"
    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)


def delete_trip(db: Session, user: User, trip_id: int) -> None:
    """Delete a trip owned by the user (including planning or unproceeded trips)."""
    trip = _get_owned_trip(db, user, trip_id)
    db.delete(trip)
    db.commit()


def delete_itinerary_version(
    db: Session,
    user: User,
    trip_id: int,
    itinerary_id: int,
) -> TripResponse:
    """Delete a specific itinerary version; promote previous version or reset stage."""
    trip = _get_owned_trip(db, user, trip_id)
    itinerary = (
        db.query(Itinerary)
        .filter(Itinerary.id == itinerary_id, Itinerary.trip_id == trip.id)
        .first()
    )
    if itinerary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Itinerary version not found.",
        )

    was_active = itinerary.is_active_version
    db.delete(itinerary)
    db.flush()

    if was_active:
        fallback = (
            db.query(Itinerary)
            .filter(Itinerary.trip_id == trip.id)
            .order_by(Itinerary.version.desc())
            .first()
        )
        if fallback is not None:
            fallback.is_active_version = True
        else:
            trip.planning_stage = "day_wise_itinerary_generation"
            if trip.status == "approved":
                trip.status = "planning"

    db.commit()
    db.refresh(trip)
    return _serialize_trip(db, trip)
