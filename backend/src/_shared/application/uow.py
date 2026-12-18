"""Unit of Work port for explicit transaction boundaries."""

from types import TracebackType
from typing import Protocol, Self


class UnitOfWork(Protocol):
    """Abstract transaction boundary coordinated by application use cases."""

    async def __aenter__(self) -> Self:
        """Enter the transactional context."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Exit the transactional context, rolling back on error."""
        ...

    async def commit(self) -> None:
        """Persist all changes made within the unit of work."""
        ...

    async def rollback(self) -> None:
        """Discard all uncommitted changes within the unit of work."""
        ...
