"""Persistent Travel Memory service (Modules 7 & 9).

Extracts durable travel preferences from completed-trip feedback while filtering
out one-time trip details (specific destinations, dates, or trip-only facts).
"""

from __future__ import annotations

import re

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models import Feedback, TravelMemory, Trip, User
from backend.schemas.feedback import FeedbackResponse
from backend.schemas.memory import (
    AdaptationComparisonItem,
    MemoryDashboardResponse,
    TravelMemoryCreate,
    TravelMemoryResponse,
    TravelMemoryUpdate,
)
from backend.services.feedback_service import list_user_feedback

# Trip-specific place names and months/dates must not become permanent preferences
ONE_TIME_TERMS = {
    "kerala",
    "ooty",
    "munnar",
    "alleppey",
    "kochi",
    "chennai",
    "goa",
    "jaipur",
    "coorg",
    "thekkady",
    "varkala",
    "bangalore",
    "bengaluru",
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
}


def is_trip_specific_preference(text: str) -> bool:
    """Return True if text appears to encode a one-time destination or date."""
    lowered = text.lower()
    if re.search(r"\b20\d{2}\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b", lowered):
        return True
    tokens = set(re.findall(r"[a-z]+", lowered))
    return bool(tokens & ONE_TIME_TERMS)


def _serialize_memory(db: Session, mem: TravelMemory) -> TravelMemoryResponse:
    source_title: str | None = None
    if mem.source_feedback_id is not None:
        fb = db.query(Feedback).filter(Feedback.id == mem.source_feedback_id).first()
        if fb and fb.trip:
            source_title = fb.trip.title
    return TravelMemoryResponse(
        id=mem.id,
        user_id=mem.user_id,
        source_feedback_id=mem.source_feedback_id,
        source_trip_title=source_title,
        preference_category=mem.preference_category,
        preference_value=mem.preference_value,
        polarity=mem.polarity,
        confidence=mem.confidence,
        is_active=mem.is_active,
        created_at=mem.created_at,
        updated_at=mem.updated_at,
    )


def extract_durable_preferences_from_feedback(
    feedback: Feedback,
) -> list[tuple[str, str, str, float]]:
    """Derive durable `(category, value, polarity, confidence)` tuples from completed feedback."""
    if not feedback.is_completed_trip_evidence:
        return []

    candidates: list[tuple[str, str, str, float]] = []

    if feedback.journey_tiring is True:
        candidates.append(
            ("journey_duration", "prefers shorter journeys", "positive", 0.9)
        )
        candidates.append(
            ("journey_duration", "finds long journeys tiring", "negative", 0.9)
        )
    elif feedback.journey_tiring is False:
        candidates.append(
            ("journey_duration", "comfortable with longer journeys", "positive", 0.8)
        )

    if feedback.itinerary_too_busy is True:
        candidates.append(
            ("pace", "prefers relaxed itineraries with fewer destinations", "positive", 0.9)
        )
        candidates.append(
            ("pace", "dislikes overly busy schedules", "negative", 0.85)
        )
    elif feedback.itinerary_too_busy is False:
        candidates.append(
            ("pace", "enjoys moderately active itineraries", "positive", 0.8)
        )

    if feedback.budget_realistic is True and feedback.accommodation_satisfactory is True:
        candidates.append(
            ("accommodation", "accepts budget-friendly accommodation", "positive", 0.85)
        )
    elif feedback.accommodation_satisfactory is False:
        candidates.append(
            ("accommodation", "dislikes low-comfort accommodation", "negative", 0.85)
        )

    if feedback.budget_realistic is False:
        candidates.append(
            ("budget", "prefers a higher budget buffer for realistic costs", "negative", 0.85)
        )

    positive_corpus = " ".join(
        [
            " ".join(feedback.enjoyed_places or []),
            feedback.free_text_notes or "",
        ]
    ).lower()
    negative_corpus = " ".join(
        [
            " ".join(feedback.disliked_activities or []),
            feedback.preferred_changes or "",
            feedback.free_text_notes or "",
        ]
    ).lower()

    if re.search(r"\b(nature|tea|hill|hills|backwater|forest|lake|waterfall|scenic|green)\b", positive_corpus):
        candidates.append(("destination_type", "likes nature destinations", "positive", 0.9))

    if re.search(r"\b(heritage|fort|palace|temple|museum|history|culture)\b", positive_corpus):
        candidates.append(("destination_type", "likes heritage and cultural destinations", "positive", 0.85))

    if re.search(r"\b(beach|coast|ocean|sea|cliff)\b", positive_corpus):
        candidates.append(("destination_type", "likes coastal and beach destinations", "positive", 0.85))

    if re.search(r"\b(quiet|peaceful|calm|serene|relaxed)\b", positive_corpus):
        candidates.append(("atmosphere", "prefers peaceful environments", "positive", 0.85))

    if re.search(r"\b(crowd|crowded|crowds|traffic|noisy)\b", negative_corpus):
        candidates.append(("crowd_level", "dislikes crowded places", "negative", 0.9))

    if re.search(r"\b(fewer destination|fewer places|too many places|hectic|rushed|packed)\b", negative_corpus):
        candidates.append(("pace", "prefers fewer destinations per trip", "positive", 0.9))

    if re.search(r"\b(long bus|long drive|long journey|long travel|tiring)\b", negative_corpus):
        candidates.append(("journey_duration", "prefers shorter journeys", "positive", 0.9))

    # Deduplicate while preserving order and excluding trip-specific strings
    seen: set[tuple[str, str]] = set()
    unique: list[tuple[str, str, str, float]] = []
    for cat, val, pol, conf in candidates:
        if is_trip_specific_preference(val):
            continue
        key = (cat, val.lower())
        if key not in seen:
            seen.add(key)
            unique.append((cat, val, pol, conf))
    return unique


def learn_memories_from_feedback(
    db: Session,
    user: User,
    feedback: Feedback,
) -> list[TravelMemoryResponse]:
    """Upsert durable TravelMemory rows derived from a completed trip's feedback."""
    trip = db.query(Trip).filter(Trip.id == feedback.trip_id, Trip.user_id == user.id).first()
    if trip is None or trip.status != "completed" or not feedback.is_completed_trip_evidence:
        return []

    extracted = extract_durable_preferences_from_feedback(feedback)
    saved_rows: list[TravelMemory] = []

    for category, value, polarity, confidence in extracted:
        existing = (
            db.query(TravelMemory)
            .filter(
                TravelMemory.user_id == user.id,
                TravelMemory.preference_category == category,
                TravelMemory.preference_value == value,
            )
            .first()
        )
        if existing is not None:
            existing.polarity = polarity
            existing.source_feedback_id = feedback.id
            existing.confidence = min(0.98, round(max(existing.confidence, confidence) + 0.03, 2))
            saved_rows.append(existing)
        else:
            mem = TravelMemory(
                user_id=user.id,
                source_feedback_id=feedback.id,
                preference_category=category,
                preference_value=value,
                polarity=polarity,
                confidence=confidence,
                is_active=True,
            )
            db.add(mem)
            saved_rows.append(mem)

    db.commit()
    for row in saved_rows:
        db.refresh(row)
    return [_serialize_memory(db, row) for row in saved_rows]


def sync_memories_from_all_completed_feedback(
    db: Session,
    user: User,
) -> list[TravelMemoryResponse]:
    """Idempotently learn memories from all completed-trip feedback owned by the user."""
    feedback_rows = (
        db.query(Feedback)
        .filter(
            Feedback.user_id == user.id,
            Feedback.is_completed_trip_evidence.is_(True),
        )
        .order_by(Feedback.created_at.asc(), Feedback.id.asc())
        .all()
    )
    for fb in feedback_rows:
        learn_memories_from_feedback(db, user, fb)
    return list_user_memories(db, user)


def get_active_memory_context(db: Session, user: User) -> list[dict]:
    """Return active learned memories enriched with source completed trip destination."""
    rows = (
        db.query(TravelMemory)
        .filter(TravelMemory.user_id == user.id, TravelMemory.is_active.is_(True))
        .order_by(TravelMemory.confidence.desc(), TravelMemory.id.asc())
        .all()
    )
    context: list[dict] = []
    for mem in rows:
        source_trip: str | None = None
        if mem.source_feedback_id is not None:
            fb = db.query(Feedback).filter(Feedback.id == mem.source_feedback_id).first()
            if fb and fb.trip:
                source_trip = fb.trip.destination
        context.append(
            {
                "id": mem.id,
                "category": mem.preference_category,
                "preference_value": mem.preference_value,
                "polarity": mem.polarity,
                "confidence": mem.confidence,
                "source_trip": source_trip,
            }
        )
    return context


def list_user_memories(db: Session, user: User) -> list[TravelMemoryResponse]:
    """List all learned preferences for the authenticated user."""
    rows = (
        db.query(TravelMemory)
        .filter(TravelMemory.user_id == user.id)
        .order_by(TravelMemory.updated_at.desc(), TravelMemory.id.desc())
        .all()
    )
    return [_serialize_memory(db, r) for r in rows]


def create_manual_memory(
    db: Session,
    user: User,
    payload: TravelMemoryCreate,
) -> TravelMemoryResponse:
    """Allow the user to explicitly add a permanent travel preference."""
    value = payload.preference_value.strip()
    if is_trip_specific_preference(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One-time destinations or dates cannot be stored as permanent preferences.",
        )

    mem = TravelMemory(
        user_id=user.id,
        source_feedback_id=None,
        preference_category=payload.preference_category.strip().lower(),
        preference_value=value,
        polarity=payload.polarity,
        confidence=payload.confidence,
        is_active=True,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return _serialize_memory(db, mem)


def update_memory(
    db: Session,
    user: User,
    memory_id: int,
    payload: TravelMemoryUpdate,
) -> TravelMemoryResponse:
    """Correct, edit, or toggle active status of a learned preference."""
    mem = (
        db.query(TravelMemory)
        .filter(TravelMemory.id == memory_id, TravelMemory.user_id == user.id)
        .first()
    )
    if mem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "preference_value" in updates and updates["preference_value"]:
        cleaned_val = updates["preference_value"].strip()
        if is_trip_specific_preference(cleaned_val):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One-time destinations or dates cannot be stored as permanent preferences.",
            )
        updates["preference_value"] = cleaned_val

    for field, value in updates.items():
        setattr(mem, field, value)

    db.commit()
    db.refresh(mem)
    return _serialize_memory(db, mem)


def delete_memory(db: Session, user: User, memory_id: int) -> None:
    """Delete a learned preference owned by the authenticated user."""
    mem = (
        db.query(TravelMemory)
        .filter(TravelMemory.id == memory_id, TravelMemory.user_id == user.id)
        .first()
    )
    if mem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    db.delete(mem)
    db.commit()


def get_memory_dashboard(db: Session, user: User) -> MemoryDashboardResponse:
    """Assemble the complete transparent Travel Memory Dashboard payload (Module 9)."""
    from backend.services.trip_service import list_trips

    memories = list_user_memories(db, user)
    positive = [m for m in memories if m.polarity == "positive"]
    negative = [m for m in memories if m.polarity == "negative"]
    active_count = sum(1 for m in memories if m.is_active)

    all_trips = list_trips(db, user)
    completed_trips = [t for t in all_trips if t.status == "completed"]
    feedback_history: list[FeedbackResponse] = list_user_feedback(db, user)

    comparisons = [
        AdaptationComparisonItem(
            trip_id=t.id,
            trip_title=t.title,
            destination=t.destination,
            status=t.status,
            rationale=t.active_itinerary.rationale if t.active_itinerary else None,
        )
        for t in reversed(all_trips)
        if t.active_itinerary is not None
    ]

    return MemoryDashboardResponse(
        total_memories=len(memories),
        active_memories_count=active_count,
        positive_memories=positive,
        negative_memories=negative,
        completed_trips_count=len(completed_trips),
        completed_trips=completed_trips,
        feedback_history=feedback_history,
        adaptation_comparisons=comparisons,
    )
