"""Pydantic schemas for authentication and user identity endpoints."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.access.domain.roles import Role


class LoginRequest(BaseModel):
    """Credentials payload for obtaining access and refresh tokens."""

    email: str
    password: str


class RefreshRequest(BaseModel):
    """Payload for rotating a refresh token."""

    refresh_token: str


class LogoutRequest(BaseModel):
    """Optional refresh token payload for explicit session revocation."""

    refresh_token: str | None = None


class TokenResponse(BaseModel):
    """JWT token pair response contract."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserMeResponse(BaseModel):
    """Authenticated user profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: Role
    is_active: bool
