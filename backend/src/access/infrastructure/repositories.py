"""SQLAlchemy repositories and Unit of Work for the access bounded context."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.access.application.ports import RefreshTokenRecord
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.infrastructure.database.models.access import RefreshTokenModel, UserModel


class SqlAlchemyUserRepository:
    """SQLAlchemy repository for User entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: UserModel) -> User:
        return User(
            id=model.id,
            email=model.email,
            hashed_password=model.hashed_password,
            role=Role(model.role),
            is_active=model.is_active,
            token_version=model.token_version,
        )

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Retrieve a user by primary key."""
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_id_for_update(self, user_id: UUID) -> User | None:
        """Retrieve and lock a user row for update."""
        stmt = select(UserModel).where(UserModel.id == user_id).with_for_update()
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_email(self, email: str) -> User | None:
        """Retrieve a user by normalized email."""
        stmt = select(UserModel).where(UserModel.email == email.strip().lower())
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def add(self, user: User) -> None:
        """Persist a new user."""
        self._session.add(
            UserModel(
                id=user.id,
                email=user.email,
                hashed_password=user.hashed_password,
                role=user.role.value,
                is_active=user.is_active,
                token_version=user.token_version,
            )
        )

    async def save(self, user: User) -> None:
        """Persist state changes on an existing user."""
        stmt = (
            update(UserModel)
            .where(UserModel.id == user.id)
            .values(
                email=user.email,
                hashed_password=user.hashed_password,
                role=user.role.value,
                is_active=user.is_active,
                token_version=user.token_version,
            )
        )
        await self._session.execute(stmt)


class SqlAlchemyRefreshTokenRepository:
    """SQLAlchemy repository for refresh token rotation and revocation."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_record(model: RefreshTokenModel) -> RefreshTokenRecord:
        return RefreshTokenRecord(
            jti=model.jti,
            user_id=model.user_id,
            expires_at=model.expires_at,
            revoked=model.revoked,
        )

    async def add(self, record: RefreshTokenRecord) -> None:
        """Store a newly issued refresh token record."""
        self._session.add(
            RefreshTokenModel(
                jti=record.jti,
                user_id=record.user_id,
                expires_at=record.expires_at,
                revoked=record.revoked,
            )
        )

    async def get_by_jti_for_update(self, jti: UUID) -> RefreshTokenRecord | None:
        """Retrieve and lock a refresh token record by its JTI."""
        stmt = (
            select(RefreshTokenModel)
            .where(RefreshTokenModel.jti == jti)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_record(model) if model is not None else None

    async def revoke(self, jti: UUID) -> None:
        """Mark a specific refresh token as revoked."""
        stmt = (
            update(RefreshTokenModel)
            .where(RefreshTokenModel.jti == jti)
            .values(revoked=True)
        )
        await self._session.execute(stmt)

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        """Revoke all active refresh tokens belonging to a user."""
        stmt = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked.is_(False),
            )
            .values(revoked=True)
        )
        await self._session.execute(stmt)


class SqlAlchemyAccessUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work wiring access repositories."""

    users: SqlAlchemyUserRepository
    refresh_tokens: SqlAlchemyRefreshTokenRepository

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind access repositories."""
        await super().__aenter__()
        self.users = SqlAlchemyUserRepository(self.session)
        self.refresh_tokens = SqlAlchemyRefreshTokenRepository(self.session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Exit transactional context."""
        await super().__aexit__(exc_type, exc, tb)
