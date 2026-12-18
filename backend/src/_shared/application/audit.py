"""Audit log port for critical workflow and master-data mutations."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID


class AuditAction(StrEnum):
    """Enumerated auditable actions across bounded contexts."""

    SUBMIT = "SUBMIT"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    CANCEL = "CANCEL"
    COMPLETE = "COMPLETE"
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DEACTIVATE = "DEACTIVATE"
    REPARENT = "REPARENT"


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """Immutable audit record emitted by use cases."""

    actor_id: UUID
    action: AuditAction
    entity_type: str
    entity_id: UUID
    details: dict[str, str] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class AuditLogPort(Protocol):
    """Port for persisting immutable audit entries within a unit of work."""

    async def record(self, entry: AuditEntry) -> None:
        """Record an audit entry."""
        ...
