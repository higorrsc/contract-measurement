"""SQLAlchemy adapter for AuditLogPort."""

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src._shared.application.audit import AuditEntry
from src.infrastructure.database.models.master_data import AuditLogModel


class SqlAlchemyAuditLog:
    """Persist audit entries inside the active SQLAlchemy transaction."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    async def record(self, entry: AuditEntry) -> None:
        """Stage an immutable AuditLogModel row."""
        self._session.add(
            AuditLogModel(
                id=uuid4(),
                actor_id=entry.actor_id,
                action=entry.action.value,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                details=dict(entry.details),
                occurred_at=entry.occurred_at,
            )
        )
