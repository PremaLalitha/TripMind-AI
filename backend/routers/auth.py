"""Authentication API endpoints: register, login, logout, and current user."""

from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.models import User
from backend.schemas.auth import (
    AuthResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserResponse,
)
from backend.services.auth_service import (
    authenticate_user,
    bearer_scheme,
    create_access_token,
    decode_access_token,
    get_current_user,
    register_user,
    revoke_token,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new traveller account",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Create a user account and empty profile, then return a Bearer token."""
    user = register_user(db, payload)
    token = create_access_token(user.id, settings)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Log in with username or email",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """Verify credentials and return a signed JWT Bearer token."""
    user = authenticate_user(db, payload.identifier, payload.password)
    token = create_access_token(user.id, settings)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Log out and revoke current token",
)
def logout(
    _current_user: User = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Revoke the current Bearer token so it can no longer be used."""
    token_payload = decode_access_token(credentials.credentials, settings)
    revoke_token(token_payload["jti"])
    return MessageResponse(message="Logged out successfully.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the currently authenticated user",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated traveller's account details."""
    return UserResponse.model_validate(current_user)
