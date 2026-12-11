"""Pydantic schemas for Persistent Travel Memory and Memory Dashboard (Modules 7 & 9)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.feedback import FeedbackResponse
from backend.schemas.trip import TripResponse


class TravelMemoryCreate(BaseModel):
    """Payload to manually add a permanent travel preference."""

    preference_category: str = Field(..., min_length=2, max_length=100)
    preference_value: str = Field(..., min_length=3, max_length=255)
    polarity: Literal["positive", "negative"]
    confidence: float = Field(default=0.9, ge=0.1, le=1.0)


class TravelMemoryUpdate(BaseModel):
    """Payload to correct, toggle, or update a learned preference."""

    preference_category: str | None = Field(default=None, min_length=2, max_length=100)
    preference_value: str | None = Field(default=None, min_length=3, max_length=255)
    polarity: Literal["positive", "negative"] | None = None
    confidence: float | None = Field(default=None, ge=0.1, le=1.0)
    is_active: bool | None = None


class TravelMemoryResponse(BaseModel):
    """Serialized persistent travel memory record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    source_feedback_id: int | None
    source_trip_title: str | None = None
    preference_category: str
    preference_value: str
    polarity: str
    confidence: float
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AdaptationComparisonItem(BaseModel):
    """Shows how a trip's itinerary rationale reflects learned preferences."""

    trip_id: int
    trip_title: str
    destination: str
    status: str
    rationale: str | None = None


class MemoryDashboardResponse(BaseModel):
    """Aggregated transparent view for the Travel Memory Dashboard (Module 9)."""

    total_memories: int
    active_memories_count: int
    positive_memories: list[TravelMemoryResponse]
    negative_memories: list[TravelMemoryResponse]
    completed_trips_count: int
    completed_trips: list[TripResponse]
    feedback_history: list[FeedbackResponse]
    adaptation_comparisons: list[AdaptationComparisonItem]
