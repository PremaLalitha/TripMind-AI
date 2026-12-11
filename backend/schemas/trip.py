"""Pydantic schemas for Step-by-Step Trip Planning (Module 4) and Itinerary Management (Module 5)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PLANNING_STAGES: tuple[str, ...] = (
    "requirement_collection",
    "destination_understanding",
    "attraction_selection",
    "transportation_planning",
    "accommodation_planning",
    "day_wise_itinerary_generation",
    "budget_estimation",
    "user_review_and_modifications",
    "final_itinerary_approval",
)

PlanningStageLiteral = Literal[
    "requirement_collection",
    "destination_understanding",
    "attraction_selection",
    "transportation_planning",
    "accommodation_planning",
    "day_wise_itinerary_generation",
    "budget_estimation",
    "user_review_and_modifications",
    "final_itinerary_approval",
]


class DayPlanItem(BaseModel):
    """Single day inside a day-wise travel itinerary."""

    day_number: int = Field(..., ge=1, le=60)
    destination: str = Field(..., min_length=1, max_length=200)
    places_to_visit: list[str] = Field(default_factory=list)
    activities: list[str] = Field(default_factory=list)
    approx_travel_time: str = Field(..., min_length=1, max_length=200)
    estimated_expenses: float = Field(..., ge=0)
    rest_periods: str = Field(..., min_length=1, max_length=200)


class GeneratedItineraryPayload(BaseModel):
    """Validated structure produced by Llama for a complete itinerary."""

    title: str = Field(..., min_length=1, max_length=200)
    summary: str = Field(..., min_length=1)
    rationale: str = Field(..., min_length=1)
    day_plans: list[DayPlanItem] = Field(..., min_length=1)


class TripCreate(BaseModel):
    """Payload to create a new trip plan."""

    title: str | None = Field(default=None, max_length=200)
    destination: str = Field(..., min_length=1, max_length=200)
    origin: str | None = Field(default=None, max_length=150)
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int = Field(default=3, ge=1, le=60)
    travellers_count: int = Field(default=1, ge=1, le=50)
    budget_amount: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=10)
    interests: list[str] = Field(default_factory=list)
    transport_preference: str | None = Field(default=None, max_length=100)
    accommodation_preference: str | None = Field(default=None, max_length=100)


class TripUpdate(BaseModel):
    """Payload to update trip requirements or budget."""

    title: str | None = Field(default=None, max_length=200)
    destination: str | None = Field(default=None, max_length=200)
    origin: str | None = Field(default=None, max_length=150)
    start_date: date | None = None
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=1, le=60)
    travellers_count: int | None = Field(default=None, ge=1, le=50)
    budget_amount: float | None = Field(default=None, ge=0)
    interests: list[str] | None = None
    transport_preference: str | None = Field(default=None, max_length=100)
    accommodation_preference: str | None = Field(default=None, max_length=100)


class StageActionRequest(BaseModel):
    """Move to a planning stage or accept/reject/request alternatives."""

    action: Literal["advance", "accept", "reject", "request_alternatives", "set_stage"]
    target_stage: PlanningStageLiteral | None = None
    note: str | None = Field(default=None, max_length=500)


class GenerateItineraryRequest(BaseModel):
    """Optional user guidance and preference override when generating an itinerary."""

    feedback_note: str | None = Field(default=None, max_length=1000)
    override_memories: bool = False
    ignored_memory_ids: list[int] = Field(default_factory=list)


class ItineraryEditRequest(BaseModel):
    """Save manual edits (add/remove destinations, rearrange activities, change budgets)."""

    title: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    rationale: str | None = None
    day_plans: list[DayPlanItem] = Field(..., min_length=1)
    budget_amount: float | None = Field(default=None, ge=0)


class RegenerateDayRequest(BaseModel):
    """Regenerate a single day inside the active itinerary using Llama."""

    day_number: int = Field(..., ge=1, le=60)
    instruction: str = Field(..., min_length=3, max_length=500)


class ItineraryResponse(BaseModel):
    """Serialized itinerary version."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    version: int
    title: str
    summary: str | None
    total_estimated_cost: float | None
    cost_notes: str | None
    day_plans: list[DayPlanItem]
    rationale: str | None
    is_approved: bool
    is_active_version: bool
    created_at: datetime
    updated_at: datetime


class TripResponse(BaseModel):
    """Serialized trip with its active itinerary (if generated) and map coordinates."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    destination: str
    origin: str | None
    start_date: date | None
    end_date: date | None
    duration_days: int | None
    travellers_count: int
    budget_amount: float | None
    currency: str
    interests: list[str]
    transport_preference: str | None
    accommodation_preference: str | None
    planning_stage: str
    status: str
    active_itinerary: ItineraryResponse | None = None
    coordinates: dict | None = None
    created_at: datetime
    updated_at: datetime
