"""Post-trip feedback service enforcing completed-trip evidence rules (Module 6)."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models import Feedback, Trip, User
from backend.schemas.feedback import FeedbackCreate, FeedbackResponse


def _serialize_feedback(fb: Feedback, trip: Trip | None = None) -> FeedbackResponse:
    linked_trip = trip or fb.trip
    return FeedbackResponse(
        id=fb.id,
        user_id=fb.user_id,
        trip_id=fb.trip_id,
        trip_title=linked_trip.title if linked_trip else None,
        trip_destination=linked_trip.destination if linked_trip else None,
        overall_rating=fb.overall_rating,
        enjoyed_places=fb.enjoyed_places or [],
        disliked_activities=fb.disliked_activities or [],
        journey_tiring=fb.journey_tiring,
        itinerary_too_busy=fb.itinerary_too_busy,
        budget_realistic=fb.budget_realistic,
        accommodation_satisfactory=fb.accommodation_satisfactory,
        preferred_changes=fb.preferred_changes,
        free_text_notes=fb.free_text_notes,
        is_completed_trip_evidence=fb.is_completed_trip_evidence,
        created_at=fb.created_at,
    )


def submit_feedback(db: Session, user: User, payload: FeedbackCreate) -> FeedbackResponse:
    """Persist post-trip feedback only if the trip belongs to the user and is completed."""
    trip = (
        db.query(Trip)
        .filter(Trip.id == payload.trip_id, Trip.user_id == user.id)
        .first()
    )
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trip not found.",
        )

    if trip.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Post-trip feedback can only be submitted after the trip is marked completed.",
        )

    enjoyed = [item.strip() for item in payload.enjoyed_places if item and item.strip()]
    disliked = [item.strip() for item in payload.disliked_activities if item and item.strip()]

    feedback = Feedback(
        user_id=user.id,
        trip_id=trip.id,
        overall_rating=payload.overall_rating,
        enjoyed_places=enjoyed,
        disliked_activities=disliked,
        journey_tiring=payload.journey_tiring,
        itinerary_too_busy=payload.itinerary_too_busy,
        budget_realistic=payload.budget_realistic,
        accommodation_satisfactory=payload.accommodation_satisfactory,
        preferred_changes=payload.preferred_changes.strip() if payload.preferred_changes else None,
        free_text_notes=payload.free_text_notes.strip() if payload.free_text_notes else None,
        is_completed_trip_evidence=True,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    # Automatically learn durable travel preferences from completed-trip feedback
    from backend.services.memory_service import learn_memories_from_feedback

    learn_memories_from_feedback(db, user, feedback)
    return _serialize_feedback(feedback, trip=trip)


def list_user_feedback(db: Session, user: User) -> list[FeedbackResponse]:
    """List all post-trip feedback submitted by the authenticated user."""
    rows = (
        db.query(Feedback)
        .filter(Feedback.user_id == user.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .all()
    )
    return [_serialize_feedback(row) for row in rows]


def list_trip_feedback(db: Session, user: User, trip_id: int) -> list[FeedbackResponse]:
    """List feedback entries for a single trip owned by the authenticated user."""
    trip = db.query(Trip).filter(Trip.id == trip_id, Trip.user_id == user.id).first()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found.")

    rows = (
        db.query(Feedback)
        .filter(Feedback.trip_id == trip.id, Feedback.user_id == user.id)
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .all()
    )
    return [_serialize_feedback(row, trip=trip) for row in rows]


def delete_feedback(db: Session, user: User, feedback_id: int) -> None:
    """Delete a feedback entry owned by the authenticated user."""
    fb = (
        db.query(Feedback)
        .filter(Feedback.id == feedback_id, Feedback.user_id == user.id)
        .first()
    )
    if fb is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feedback not found.")
    db.delete(fb)
    db.commit()
