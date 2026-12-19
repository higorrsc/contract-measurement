"""Password hashing and JWT token service adapters."""

from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash

from src._shared.domain.exceptions import UnauthorizedError
from src._shared.infrastructure.config import Settings
from src.access.application.ports import TokenClaims
from src.access.domain.entities import User
from src.access.domain.roles import Role


class Argon2PasswordHasher:
    """PasswordHasher adapter backed by pwdlib Argon2."""

    def __init__(self) -> None:
        """Initialize recommended Argon2 password hasher."""
        self._hasher = PasswordHash.recommended()

    def hash(self, plain_password: str) -> str:
        """Hash a plaintext password using Argon2."""
        return self._hasher.hash(plain_password)

    def verify(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against an Argon2 hash."""
        return self._hasher.verify(plain_password, hashed_password)


class JwtTokenService:
    """TokenService adapter backed by PyJWT."""

    def __init__(self, settings: Settings) -> None:
        """Initialize JWT signing parameters from Settings."""
        self._secret_key = settings.jwt_secret_key
        self._algorithm = settings.jwt_algorithm
        self._access_ttl_minutes = settings.jwt_access_ttl_minutes
        self._refresh_ttl_days = settings.jwt_refresh_ttl_days

    @property
    def access_ttl_seconds(self) -> int:
        """Return configured access token TTL in seconds."""
        return self._access_ttl_minutes * 60

    def create_access_token(self, user: User) -> str:
        """Create a signed short-lived access JWT for the user."""
        now = datetime.now(UTC)
        exp = now + timedelta(minutes=self._access_ttl_minutes)
        payload = {
            "sub": str(user.id),
            "role": user.role.value,
            "token_version": user.token_version,
            "type": "access",
            "jti": str(uuid4()),
            "exp": exp,
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def create_refresh_token(self, user: User, jti: UUID) -> tuple[str, datetime]:
        """Create a signed refresh JWT and return (token, expires_at)."""
        now = datetime.now(UTC)
        exp = now + timedelta(days=self._refresh_ttl_days)
        payload = {
            "sub": str(user.id),
            "role": user.role.value,
            "token_version": user.token_version,
            "type": "refresh",
            "jti": str(jti),
            "exp": exp,
        }
        token = jwt.encode(payload, self._secret_key, algorithm=self._algorithm)
        return token, exp

    def decode_token(self, token: str) -> TokenClaims:
        """Decode and validate signature and expiration of a JWT."""
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
            )
        except InvalidTokenError as exc:
            raise UnauthorizedError("Invalid or expired token.") from exc

        try:
            token_type_raw = payload["type"]
            if token_type_raw not in ("access", "refresh"):
                raise ValueError("Unsupported token type")
            token_type = cast(Literal["access", "refresh"], token_type_raw)
            return TokenClaims(
                sub=UUID(str(payload["sub"])),
                role=Role(str(payload["role"])),
                token_version=int(payload["token_version"]),
                token_type=token_type,
                jti=UUID(str(payload["jti"])),
                exp=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise UnauthorizedError("Malformed token claims.") from exc
