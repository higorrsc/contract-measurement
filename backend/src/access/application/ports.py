"""Application ports for password hashing, JWT tokens, and refresh rotation."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from src.access.domain.entities import User
from src.access.domain.roles import Role


@dataclass(frozen=True, slots=True)
class TokenClaims:
    """Validated JWT claims extracted from an access or refresh token."""

    sub: UUID
    role: Role
    token_version: int
    token_type: Literal["access", "refresh"]
    jti: UUID
    exp: datetime


@dataclass(slots=True)
class RefreshTokenRecord:
    """Persisted refresh token state for rotation and revocation."""

    jti: UUID
    user_id: UUID
    expires_at: datetime
    revoked: bool = False


class PasswordHasher(Protocol):
    """Port for hashing and verifying user passwords."""

    def hash(self, plain_password: str) -> str:
        """Hash a plaintext password."""
        ...

    def verify(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against a stored hash."""
        ...


class TokenService(Protocol):
    """Port for issuing and decoding signed access and refresh tokens."""

    @property
    def access_ttl_seconds(self) -> int:
        """Return configured access token TTL in seconds."""
        ...

    def create_access_token(self, user: User) -> str:
        """Create a signed short-lived access JWT for the user."""
        ...

    def create_refresh_token(self, user: User, jti: UUID) -> tuple[str, datetime]:
        """Create a signed refresh JWT and return (token, expires_at)."""
        ...

    def decode_token(self, token: str) -> TokenClaims:
        """Decode and validate signature and expiration of a JWT."""
        ...


class RefreshTokenRepository(Protocol):
    """Persistence contract for refresh token rotation and revocation."""

    async def add(self, record: RefreshTokenRecord) -> None:
        """Store a newly issued refresh token record."""
        ...

    async def get_by_jti_for_update(self, jti: UUID) -> RefreshTokenRecord | None:
        """Retrieve and lock a refresh token record by its JTI."""
        ...

    async def revoke(self, jti: UUID) -> None:
        """Mark a specific refresh token as revoked."""
        ...

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        """Revoke all active refresh tokens belonging to a user."""
        ...
