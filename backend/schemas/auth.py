"""Pydantic schemas for user registration, login, and authentication responses."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Payload to register a new traveller account."""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=72)
    full_name: str | None = Field(default=None, max_length=150)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        """Normalize and validate username characters."""
        cleaned = value.strip()
        if not cleaned.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, underscores, and hyphens.")
        return cleaned


class LoginRequest(BaseModel):
    """Payload to log in with either username or email."""

    identifier: str = Field(..., min_length=3, max_length=255, description="Username or email address")
    password: str = Field(..., min_length=1, max_length=72)


class UserResponse(BaseModel):
    """Public representation of a registered user (never exposes password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    username: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    """Authentication response containing a Bearer JWT and user summary."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class MessageResponse(BaseModel):
    """Generic status message response."""

    message: str
