"""Application DTOs and use cases for authentication and token lifecycle."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from src._shared.application.uow import UnitOfWork
from src._shared.domain.exceptions import UnauthorizedError
from src.access.application.ports import (
    PasswordHasher,
    RefreshTokenRecord,
    RefreshTokenRepository,
    TokenService,
)
from src.access.domain.entities import User, UserRepository


class AccessUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work exposing access repositories."""

    @property
    def users(self) -> UserRepository:
        """Return the UserRepository bound to this unit of work."""
        ...

    @property
    def refresh_tokens(self) -> RefreshTokenRepository:
        """Return the RefreshTokenRepository bound to this unit of work."""
        ...


@dataclass(frozen=True, slots=True)
class TokenPairResult:
    """Issued access and refresh tokens returned by authentication flows."""

    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "bearer"


class AuthenticateUserUseCase:
    """Authenticate user credentials and issue access + refresh tokens."""

    def __init__(
        self,
        uow: AccessUnitOfWork,
        password_hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        """Initialize dependencies."""
        self._uow = uow
        self._password_hasher = password_hasher
        self._token_service = token_service

    async def execute(self, email: str, password: str) -> TokenPairResult:
        """Verify credentials and issue a new token pair."""
        normalized_email = email.strip().lower()
        async with self._uow as uow:
            user = await uow.users.get_by_email(normalized_email)
            if user is None or not self._password_hasher.verify(
                password, user.hashed_password
            ):
                raise UnauthorizedError("Invalid email or password.")
            user.ensure_active()

            jti = uuid4()
            access_token = self._token_service.create_access_token(user)
            refresh_token, expires_at = self._token_service.create_refresh_token(
                user, jti
            )
            await uow.refresh_tokens.add(
                RefreshTokenRecord(
                    jti=jti,
                    user_id=user.id,
                    expires_at=expires_at,
                )
            )
            await uow.commit()

        return TokenPairResult(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=self._token_service.access_ttl_seconds,
        )


class RefreshTokenUseCase:
    """Rotate a valid refresh token and issue a fresh token pair."""

    def __init__(
        self,
        uow: AccessUnitOfWork,
        token_service: TokenService,
    ) -> None:
        """Initialize dependencies."""
        self._uow = uow
        self._token_service = token_service

    async def execute(self, refresh_token: str) -> TokenPairResult:
        """Validate refresh token, detect replay, and rotate tokens."""
        claims = self._token_service.decode_token(refresh_token)
        if claims.token_type != "refresh":
            raise UnauthorizedError("Invalid token type; expected refresh token.")

        async with self._uow as uow:
            record = await uow.refresh_tokens.get_by_jti_for_update(claims.jti)
            if (
                record is None
                or record.revoked
                or record.expires_at <= datetime.now(UTC)
            ):
                if record is not None and record.revoked:
                    # Replay of a rotated/revoked refresh token revokes all sessions.
                    await uow.refresh_tokens.revoke_all_for_user(record.user_id)
                    await uow.commit()
                raise UnauthorizedError("Refresh token is invalid or revoked.")

            user = await uow.users.get_by_id(claims.sub)
            if user is None or claims.token_version != user.token_version:
                raise UnauthorizedError("Token has been invalidated.")
            user.ensure_active()

            await uow.refresh_tokens.revoke(record.jti)
            new_jti = uuid4()
            new_access = self._token_service.create_access_token(user)
            new_refresh, expires_at = self._token_service.create_refresh_token(
                user, new_jti
            )
            await uow.refresh_tokens.add(
                RefreshTokenRecord(
                    jti=new_jti,
                    user_id=user.id,
                    expires_at=expires_at,
                )
            )
            await uow.commit()

        return TokenPairResult(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_in=self._token_service.access_ttl_seconds,
        )


class LogoutUseCase:
    """Revoke user refresh tokens and bump token_version to end active sessions."""

    def __init__(
        self,
        uow: AccessUnitOfWork,
        token_service: TokenService,
    ) -> None:
        """Initialize dependencies."""
        self._uow = uow
        self._token_service = token_service

    async def execute(self, user_id: UUID, refresh_token: str | None = None) -> None:
        """Invalidate current session tokens for the authenticated user."""
        async with self._uow as uow:
            user = await uow.users.get_by_id_for_update(user_id)
            if user is not None:
                user.increment_token_version()
                await uow.users.save(user)
            if refresh_token is not None:
                try:
                    claims = self._token_service.decode_token(refresh_token)
                except UnauthorizedError:
                    claims = None
                if claims is not None and claims.token_type == "refresh":
                    await uow.refresh_tokens.revoke(claims.jti)
            await uow.refresh_tokens.revoke_all_for_user(user_id)
            await uow.commit()


class VerifyAccessTokenUseCase:
    """Validate an access JWT against current user state and token_version."""

    def __init__(
        self,
        uow: AccessUnitOfWork,
        token_service: TokenService,
    ) -> None:
        """Initialize dependencies."""
        self._uow = uow
        self._token_service = token_service

    async def execute(self, access_token: str) -> User:
        """Return the active User if the access token is valid and current."""
        claims = self._token_service.decode_token(access_token)
        if claims.token_type != "access":
            raise UnauthorizedError("Invalid token type; expected access token.")

        async with self._uow as uow:
            user = await uow.users.get_by_id(claims.sub)
            if user is None or claims.token_version != user.token_version:
                raise UnauthorizedError("Access token is no longer valid.")
            user.ensure_active()
            return user
