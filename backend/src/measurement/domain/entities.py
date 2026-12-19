"""MeasurementBulletin aggregate, state machine, and repository contract."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import (
    ConflictError,
    DomainValidationError,
    ForbiddenError,
)
from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage


class BulletinStatus(StrEnum):
    """Strict state machine statuses for a measurement bulletin."""

    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    REJECTED = "REJECTED"
    APPROVED = "APPROVED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True, slots=True)
class BulletinAllocation:
    """Draft target or frozen submitted leaf allocation line."""

    id: UUID
    bulletin_id: UUID
    cost_center_id: UUID
    percentage: Percentage
    amount: Money | None = None


@dataclass(slots=True)
class MeasurementBulletin:
    """Measurement bulletin aggregate enforcing lifecycle and SoD invariants."""

    id: UUID
    contract_id: UUID
    bulletin_number: str
    period_start: date
    period_end: date
    total_amount: Money
    status: BulletinStatus
    allocations: list[BulletinAllocation]
    created_by: UUID
    submitted_by: UUID | None = None
    approved_by: UUID | None = None
    rejection_reason: str | None = None
    submitted_at: datetime | None = None
    approved_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None

    def __post_init__(self) -> None:
        """Validate core bulletin invariants."""
        normalized = self.bulletin_number.strip().upper()
        if not normalized:
            raise DomainValidationError("Bulletin number must not be empty.")
        if self.period_end < self.period_start:
            raise DomainValidationError("Bulletin period_end must be >= period_start.")
        if not self.total_amount.is_positive():
            raise DomainValidationError("Bulletin total_amount must be positive.")
        if not self.allocations:
            raise DomainValidationError(
                "Bulletin must contain at least one allocation."
            )
        self.bulletin_number = normalized

    def update_draft(
        self,
        *,
        period_start: date | None = None,
        period_end: date | None = None,
        total_amount: Money | None = None,
        allocations: list[BulletinAllocation] | None = None,
    ) -> None:
        """Edit bulletin fields while in DRAFT status only."""
        if self.status != BulletinStatus.DRAFT:
            raise ConflictError(
                f"Only DRAFT bulletins can be edited; current status is {self.status}."
            )
        next_start = period_start if period_start is not None else self.period_start
        next_end = period_end if period_end is not None else self.period_end
        if next_end < next_start:
            raise DomainValidationError("Bulletin period_end must be >= period_start.")
        if total_amount is not None:
            if not total_amount.is_positive():
                raise DomainValidationError("Bulletin total_amount must be positive.")
            self.total_amount = total_amount
        if allocations is not None:
            if not allocations:
                raise DomainValidationError(
                    "Bulletin must contain at least one allocation."
                )
            self.allocations = allocations
        self.period_start = next_start
        self.period_end = next_end

    def submit(
        self,
        *,
        actor_id: UUID,
        frozen_allocations: list[BulletinAllocation],
    ) -> None:
        """Transition DRAFT -> SUBMITTED and freeze resolved leaf allocations."""
        if self.status != BulletinStatus.DRAFT:
            raise ConflictError(
                f"Cannot submit bulletin in status {self.status}; expected DRAFT."
            )
        if not frozen_allocations:
            raise DomainValidationError(
                "Submitted bulletin must have resolved leaf allocations."
            )
        self.status = BulletinStatus.SUBMITTED
        self.submitted_by = actor_id
        self.submitted_at = datetime.now(UTC)
        self.rejection_reason = None
        self.allocations = frozen_allocations

    def approve(self, *, actor_id: UUID) -> None:
        """Transition SUBMITTED -> APPROVED while enforcing Segregation of Duties."""
        if self.status != BulletinStatus.SUBMITTED:
            raise ConflictError(
                f"Cannot approve bulletin in status {self.status}; expected SUBMITTED."
            )
        if self.submitted_by == actor_id:
            raise ForbiddenError(
                "Segregation of Duties violation: approver cannot be the submitter."
            )
        self.status = BulletinStatus.APPROVED
        self.approved_by = actor_id
        self.approved_at = datetime.now(UTC)

    def reject(self, *, reason: str) -> None:
        """Transition SUBMITTED -> REJECTED with a mandatory reason."""
        if self.status != BulletinStatus.SUBMITTED:
            raise ConflictError(
                f"Cannot reject bulletin in status {self.status}; expected SUBMITTED."
            )
        normalized_reason = reason.strip()
        if not normalized_reason:
            raise DomainValidationError("Rejection reason must not be empty.")
        self.status = BulletinStatus.REJECTED
        self.rejection_reason = normalized_reason

    def reopen(self) -> None:
        """Transition REJECTED -> DRAFT so the operator can revise and resubmit."""
        if self.status != BulletinStatus.REJECTED:
            raise ConflictError(
                f"Cannot reopen bulletin in status {self.status}; expected REJECTED."
            )
        self.status = BulletinStatus.DRAFT

    def cancel(self) -> None:
        """Cancel a pre-approval bulletin (DRAFT, SUBMITTED, or REJECTED)."""
        if self.status not in (
            BulletinStatus.DRAFT,
            BulletinStatus.SUBMITTED,
            BulletinStatus.REJECTED,
        ):
            raise ConflictError(
                f"Cannot cancel bulletin in status {self.status}; "
                "approved or completed bulletins are immutable."
            )
        self.status = BulletinStatus.CANCELLED
        self.cancelled_at = datetime.now(UTC)

    def complete(self) -> None:
        """Transition APPROVED -> COMPLETED upon supplier fiscal invoice receipt."""
        if self.status != BulletinStatus.APPROVED:
            raise ConflictError(
                f"Cannot complete bulletin in status {self.status}; expected APPROVED."
            )
        self.status = BulletinStatus.COMPLETED
        self.completed_at = datetime.now(UTC)


class MeasurementBulletinRepository(Protocol):
    """Persistence contract for MeasurementBulletin aggregates."""

    async def get_by_id(self, bulletin_id: UUID) -> MeasurementBulletin | None:
        """Retrieve a bulletin and its allocations by ID."""
        ...

    async def get_by_id_for_update(
        self, bulletin_id: UUID
    ) -> MeasurementBulletin | None:
        """Retrieve and lock a bulletin row using SELECT ... FOR UPDATE."""
        ...

    async def get_by_number(self, bulletin_number: str) -> MeasurementBulletin | None:
        """Retrieve a bulletin by normalized bulletin number."""
        ...

    async def list_all(self) -> list[MeasurementBulletin]:
        """List all measurement bulletins."""
        ...

    async def add(self, bulletin: MeasurementBulletin) -> None:
        """Persist a new bulletin and its allocations."""
        ...

    async def save(self, bulletin: MeasurementBulletin) -> None:
        """Persist state and allocation changes on an existing bulletin."""
        ...
