"""AllocationSnapshot entity and repository contract."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage


@dataclass(frozen=True, slots=True)
class AllocationSnapshot:
    """Immutable financial allocation record frozen upon bulletin approval."""

    id: UUID
    bulletin_id: UUID
    cost_center_id: UUID
    cost_center_code: str
    cost_center_path: str
    percentage: Percentage
    amount: Money
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class AllocationSnapshotRepository(Protocol):
    """Persistence contract for immutable AllocationSnapshot records."""

    async def add_many(self, snapshots: list[AllocationSnapshot]) -> None:
        """Persist a batch of immutable allocation snapshots."""
        ...

    async def list_by_bulletin(self, bulletin_id: UUID) -> list[AllocationSnapshot]:
        """List allocation snapshots for a given measurement bulletin."""
        ...
