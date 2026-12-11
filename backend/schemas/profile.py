"""Pydantic schemas for Traveller Profile management (Module 2)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TravellerProfileUpdate(BaseModel):
    """Payload to update explicit traveller preferences without assuming unset fields."""

    full_name: str | None = Field(default=None, max_length=150)
    starting_location: str | None = Field(default=None, max_length=150)
    preferred_interests: list[str] | None = Field(default=None)
    preferred_pace: str | None = Field(default=None, max_length=50)
    budget_preference: str | None = Field(default=None, max_length=50)
    accommodation_preference: str | None = Field(default=None, max_length=100)
    transport_preference: str | None = Field(default=None, max_length=100)


class TravellerProfileResponse(BaseModel):
    """Traveller profile response with completeness indicators."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str | None
    starting_location: str | None
    preferred_interests: list[str]
    preferred_pace: str | None
    budget_preference: str | None
    accommodation_preference: str | None
    transport_preference: str | None
    missing_fields: list[str]
    is_complete: bool
    created_at: datetime
    updated_at: datetime
