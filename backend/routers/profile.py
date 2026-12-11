"""Traveller Profile API endpoints (Module 2) with strict user isolation."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.schemas.profile import TravellerProfileResponse, TravellerProfileUpdate
from backend.services.auth_service import get_current_user
from backend.services.profile_service import (
    get_or_create_profile,
    serialize_profile,
    update_profile,
)

router = APIRouter(prefix="/api/profile", tags=["Traveller Profile"])


@router.get(
    "",
    response_model=TravellerProfileResponse,
    summary="Get the authenticated traveller's profile",
)
def read_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TravellerProfileResponse:
    """Return the current user's travel profile and list any missing fields."""
    profile = get_or_create_profile(db, current_user)
    return serialize_profile(profile)


@router.put(
    "",
    response_model=TravellerProfileResponse,
    summary="Update the authenticated traveller's profile",
)
def save_profile(
    payload: TravellerProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TravellerProfileResponse:
    """Update explicit travel profile preferences for the authenticated user."""
    profile = update_profile(db, current_user, payload)
    return serialize_profile(profile)
