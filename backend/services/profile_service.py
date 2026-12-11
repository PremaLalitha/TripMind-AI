"""Traveller Profile service: manages explicit user preferences without assumptions."""

from sqlalchemy.orm import Session

from backend.models import TravellerProfile, User
from backend.schemas.profile import TravellerProfileResponse, TravellerProfileUpdate

PROFILE_FIELDS = (
    "full_name",
    "starting_location",
    "preferred_interests",
    "preferred_pace",
    "budget_preference",
    "accommodation_preference",
    "transport_preference",
)


def compute_missing_profile_fields(profile: TravellerProfile) -> list[str]:
    """Return profile fields that are still unset so the assistant knows what to ask."""
    missing: list[str] = []
    for field in PROFILE_FIELDS:
        value = getattr(profile, field)
        if value is None or (isinstance(value, (list, str)) and len(value) == 0):
            missing.append(field)
    return missing


def serialize_profile(profile: TravellerProfile) -> TravellerProfileResponse:
    """Convert a TravellerProfile ORM object into an API response with missing fields."""
    missing = compute_missing_profile_fields(profile)
    return TravellerProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        full_name=profile.full_name,
        starting_location=profile.starting_location,
        preferred_interests=profile.preferred_interests or [],
        preferred_pace=profile.preferred_pace,
        budget_preference=profile.budget_preference,
        accommodation_preference=profile.accommodation_preference,
        transport_preference=profile.transport_preference,
        missing_fields=missing,
        is_complete=len(missing) == 0,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def get_or_create_profile(db: Session, user: User) -> TravellerProfile:
    """Fetch the authenticated user's profile, creating an empty one if missing."""
    profile = db.query(TravellerProfile).filter(TravellerProfile.user_id == user.id).first()
    if profile is None:
        profile = TravellerProfile(user_id=user.id, preferred_interests=[])
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(db: Session, user: User, payload: TravellerProfileUpdate) -> TravellerProfile:
    """Apply explicit partial updates to the authenticated user's profile."""
    profile = get_or_create_profile(db, user)
    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if field == "preferred_interests" and value is not None:
            cleaned = [item.strip() for item in value if item and item.strip()]
            setattr(profile, field, cleaned)
        elif isinstance(value, str):
            trimmed = value.strip()
            setattr(profile, field, trimmed if trimmed else None)
        else:
            setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile
