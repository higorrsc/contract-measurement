"""User entity and repository contract for the access bounded context."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import DomainValidationError, UnauthorizedError
from src.access.domain.roles import Role


@dataclass(slots=True)
class User:
    """Authenticated system user with fixed RBAC role and token version."""

    id: UUID
    email: str
    hashed_password: str
    role: Role
    is_active: bool = True
    token_version: int = 1

    def __post_init__(self) -> None:
        """Normalize email and validate core user invariants."""
        normalized = self.email.strip().lower()
        if not normalized or "@" not in normalized:
            raise DomainValidationError("User email must be a valid email address.")
        if self.token_version < 1:
            raise DomainValidationError("User token_version must be >= 1.")
        self.email = normalized

    def ensure_active(self) -> None:
        """Raise UnauthorizedError if the user account is inactive."""
        if not self.is_active:
            raise UnauthorizedError("User account is inactive.")

    def deactivate(self) -> None:
        """Deactivate the user and invalidate existing tokens."""
        self.is_active = False
        self.token_version += 1

    def activate(self) -> None:
        """Reactivate the user account."""
        self.is_active = True

    def increment_token_version(self) -> None:
        """Invalidate all previously issued access and refresh tokens."""
        self.token_version += 1


class UserRepository(Protocol):
    """Persistence contract for User aggregates."""

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Retrieve a user by primary key."""
        ...

    async def get_by_id_for_update(self, user_id: UUID) -> User | None:
        """Retrieve and lock a user row for update."""
        ...

    async def get_by_email(self, email: str) -> User | None:
        """Retrieve a user by normalized email."""
        ...

    async def add(self, user: User) -> None:
        """Persist a new user."""
        ...

    async def save(self, user: User) -> None:
        """Persist state changes on an existing user."""
        ...
