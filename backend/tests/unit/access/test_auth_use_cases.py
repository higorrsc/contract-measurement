"""Unit tests for access domain, security adapters, and auth use cases."""

from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import pytest

from src._shared.domain.exceptions import DomainValidationError, UnauthorizedError
from src._shared.infrastructure.config import Settings
from src.access.application.ports import RefreshTokenRecord
from src.access.application.use_cases import (
    AuthenticateUserUseCase,
    LogoutUseCase,
    RefreshTokenUseCase,
    VerifyAccessTokenUseCase,
)
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.infrastructure.security import Argon2PasswordHasher, JwtTokenService


class FakeUserRepository:
    def __init__(self, users: list[User] | None = None) -> None:
        self._users: dict[UUID, User] = {u.id: u for u in (users or [])}

    async def get_by_id(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    async def get_by_id_for_update(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return next(
            (u for u in self._users.values() if u.email == normalized),
            None,
        )

    async def add(self, user: User) -> None:
        self._users[user.id] = user

    async def save(self, user: User) -> None:
        self._users[user.id] = user


class FakeRefreshTokenRepository:
    def __init__(self) -> None:
        self.records: dict[UUID, RefreshTokenRecord] = {}

    async def add(self, record: RefreshTokenRecord) -> None:
        self.records[record.jti] = record

    async def get_by_jti_for_update(self, jti: UUID) -> RefreshTokenRecord | None:
        return self.records.get(jti)

    async def revoke(self, jti: UUID) -> None:
        if jti in self.records:
            self.records[jti].revoked = True

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        for rec in self.records.values():
            if rec.user_id == user_id:
                rec.revoked = True


class FakeAccessUnitOfWork:
    def __init__(
        self,
        users: FakeUserRepository,
        refresh_tokens: FakeRefreshTokenRepository,
    ) -> None:
        self.users = users
        self.refresh_tokens = refresh_tokens
        self.committed = False

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.committed = False


def _make_token_service() -> JwtTokenService:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        jwt_secret_key="test-secret-key-with-at-least-32-bytes",
        jwt_access_ttl_minutes=15,
        jwt_refresh_ttl_days=7,
    )
    return JwtTokenService(settings)


def test_should_reject_invalid_user_email() -> None:
    with pytest.raises(DomainValidationError):
        User(
            id=uuid4(),
            email="not-an-email",
            hashed_password="hash",
            role=Role.OPERATOR,
        )


async def test_should_authenticate_rotate_refresh_and_logout() -> None:
    hasher = Argon2PasswordHasher()
    token_service = _make_token_service()
    user = User(
        id=uuid4(),
        email="Operator@Example.com",
        hashed_password=hasher.hash("StrongPass!123"),
        role=Role.OPERATOR,
    )
    uow = FakeAccessUnitOfWork(
        users=FakeUserRepository([user]),
        refresh_tokens=FakeRefreshTokenRepository(),
    )

    tokens = await AuthenticateUserUseCase(uow, hasher, token_service).execute(
        "operator@example.com", "StrongPass!123"
    )
    assert uow.committed is True
    assert tokens.expires_in == 900

    verified = await VerifyAccessTokenUseCase(uow, token_service).execute(
        tokens.access_token
    )
    assert verified.id == user.id

    rotated = await RefreshTokenUseCase(uow, token_service).execute(
        tokens.refresh_token
    )
    assert rotated.access_token != ""
    assert rotated.refresh_token != tokens.refresh_token

    # Replay of old refresh token must fail and revoke active sessions
    with pytest.raises(UnauthorizedError):
        await RefreshTokenUseCase(uow, token_service).execute(tokens.refresh_token)

    with pytest.raises(UnauthorizedError):
        await RefreshTokenUseCase(uow, token_service).execute(rotated.refresh_token)

    # Re-authenticate then logout should invalidate access token via token_version
    tokens2 = await AuthenticateUserUseCase(uow, hasher, token_service).execute(
        "operator@example.com", "StrongPass!123"
    )
    await LogoutUseCase(uow, token_service).execute(user.id, tokens2.refresh_token)

    with pytest.raises(UnauthorizedError):
        await VerifyAccessTokenUseCase(uow, token_service).execute(tokens2.access_token)


async def test_should_reject_inactive_user_and_wrong_password() -> None:
    hasher = Argon2PasswordHasher()
    token_service = _make_token_service()
    user = User(
        id=uuid4(),
        email="admin@example.com",
        hashed_password=hasher.hash("Secret123!"),
        role=Role.ADMIN,
        is_active=False,
    )
    uow = FakeAccessUnitOfWork(
        users=FakeUserRepository([user]),
        refresh_tokens=FakeRefreshTokenRepository(),
    )

    with pytest.raises(UnauthorizedError):
        await AuthenticateUserUseCase(uow, hasher, token_service).execute(
            "admin@example.com", "WrongPass"
        )

    with pytest.raises(UnauthorizedError):
        await AuthenticateUserUseCase(uow, hasher, token_service).execute(
            "admin@example.com", "Secret123!"
        )
