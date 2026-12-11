"""Post-Trip Feedback API router (Module 6 / Phase 9)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.schemas.auth import MessageResponse
from backend.schemas.feedback import FeedbackCreate, FeedbackResponse
from backend.services.auth_service import get_current_user
from backend.services.feedback_service import (
    delete_feedback,
    list_trip_feedback,
    list_user_feedback,
    submit_feedback,
)

router = APIRouter(prefix="/api/feedback", tags=["Post-Trip Feedback"])


@router.post(
    "",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit post-trip feedback for a completed trip",
)
def create_feedback(
    payload: FeedbackCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    """Collect post-trip feedback (only allowed once a trip is marked completed)."""
    return submit_feedback(db, current_user, payload)


@router.get(
    "",
    response_model=list[FeedbackResponse],
    summary="List all post-trip feedback submitted by the user",
)
def get_all_feedback(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FeedbackResponse]:
    """Return the authenticated user's feedback history."""
    return list_user_feedback(db, current_user)


@router.get(
    "/trip/{trip_id}",
    response_model=list[FeedbackResponse],
    summary="List feedback for a specific trip",
)
def get_feedback_for_trip(
    trip_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FeedbackResponse]:
    """Return feedback entries associated with a specific owned trip."""
    return list_trip_feedback(db, current_user, trip_id)


@router.delete(
    "/{feedback_id}",
    response_model=MessageResponse,
    summary="Delete a feedback entry",
)
def remove_feedback(
    feedback_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a feedback record owned by the authenticated user."""
    delete_feedback(db, current_user, feedback_id)
    return MessageResponse(message="Feedback deleted.")
