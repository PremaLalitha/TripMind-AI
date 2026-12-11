"""Pydantic schemas for Post-Trip Feedback collection (Module 6)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FeedbackCreate(BaseModel):
    """Payload to submit structured and free-text post-trip feedback."""

    trip_id: int
    overall_rating: int = Field(..., ge=1, le=5)
    enjoyed_places: list[str] = Field(default_factory=list)
    disliked_activities: list[str] = Field(default_factory=list)
    journey_tiring: bool | None = None
    itinerary_too_busy: bool | None = None
    budget_realistic: bool | None = None
    accommodation_satisfactory: bool | None = None
    preferred_changes: str | None = Field(default=None, max_length=2000)
    free_text_notes: str | None = Field(default=None, max_length=3000)


class FeedbackResponse(BaseModel):
    """Serialized post-trip feedback record with trip summary."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    trip_id: int
    trip_title: str | None = None
    trip_destination: str | None = None
    overall_rating: int
    enjoyed_places: list[str]
    disliked_activities: list[str]
    journey_tiring: bool | None
    itinerary_too_busy: bool | None
    budget_realistic: bool | None
    accommodation_satisfactory: bool | None
    preferred_changes: str | None
    free_text_notes: str | None
    is_completed_trip_evidence: bool
    created_at: datetime
