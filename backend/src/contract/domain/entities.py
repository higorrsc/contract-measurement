"""Contract aggregate, balance ledger invariants, and repository contract."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import ConflictError, DomainValidationError
from src._shared.domain.money import Money


class ContractStatus(StrEnum):
    """Lifecycle status of a contract."""

    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    CLOSED = "CLOSED"


@dataclass(slots=True)
class Contract:
    """Contract aggregate enforcing exact non-negative balance ledger invariants."""

    id: UUID
    supplier_id: UUID
    contract_number: str
    total_value: Money
    reserved_balance: Money
    consumed_balance: Money
    status: ContractStatus
    start_date: date
    end_date: date

    def __post_init__(self) -> None:
        """Validate contract dates, number, and balance ledger invariants."""
        normalized_number = self.contract_number.strip().upper()
        if not normalized_number:
            raise DomainValidationError("Contract number must not be empty.")
        if self.end_date < self.start_date:
            raise DomainValidationError("Contract end_date must be >= start_date.")
        if not self.total_value.is_positive():
            raise DomainValidationError("Contract total_value must be positive.")
        if self.reserved_balance.is_negative():
            raise DomainValidationError("Contract reserved_balance cannot be negative.")
        if self.consumed_balance.is_negative():
            raise DomainValidationError("Contract consumed_balance cannot be negative.")
        if self.reserved_balance + self.consumed_balance > self.total_value:
            raise ConflictError(
                "Contract reserved + consumed balance cannot exceed total_value."
            )
        self.contract_number = normalized_number

    @property
    def available_balance(self) -> Money:
        """Return remaining unreserved and unconsumed contract balance."""
        return self.total_value - self.reserved_balance - self.consumed_balance

    def reserve(self, amount: Money) -> None:
        """Reserve balance when a measurement bulletin is submitted."""
        if self.status != ContractStatus.ACTIVE:
            raise ConflictError(
                f"Cannot reserve balance on contract in status {self.status}."
            )
        if not amount.is_positive():
            raise DomainValidationError("Reservation amount must be positive.")
        if amount > self.available_balance:
            raise ConflictError(
                "Insufficient available contract balance for reservation."
            )
        self.reserved_balance = self.reserved_balance + amount

    def commit_reservation(self, amount: Money) -> None:
        """Convert reserved balance into consumed balance upon bulletin approval."""
        if not amount.is_positive():
            raise DomainValidationError("Committed amount must be positive.")
        if amount > self.reserved_balance:
            raise ConflictError(
                "Cannot commit more than the contract's reserved_balance."
            )
        self.reserved_balance = self.reserved_balance - amount
        self.consumed_balance = self.consumed_balance + amount

    def release_reservation(self, amount: Money) -> None:
        """Release reserved balance when a submitted bulletin is cancelled."""
        if not amount.is_positive():
            raise DomainValidationError("Released amount must be positive.")
        if amount > self.reserved_balance:
            raise ConflictError(
                "Cannot release more than the contract's reserved_balance."
            )
        self.reserved_balance = self.reserved_balance - amount

    def update_terms(
        self,
        *,
        total_value: Money | None = None,
        status: ContractStatus | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> None:
        """Update contract terms while preserving ledger invariants."""
        next_start = start_date if start_date is not None else self.start_date
        next_end = end_date if end_date is not None else self.end_date
        if next_end < next_start:
            raise DomainValidationError("Contract end_date must be >= start_date.")

        if total_value is not None:
            if not total_value.is_positive():
                raise DomainValidationError("Contract total_value must be positive.")
            committed_floor = self.reserved_balance + self.consumed_balance
            if total_value < committed_floor:
                raise ConflictError(
                    "New total_value cannot be lower than reserved + consumed balance."
                )
            self.total_value = total_value

        self.start_date = next_start
        self.end_date = next_end
        if status is not None:
            self.status = status


class ContractRepository(Protocol):
    """Persistence contract for Contract aggregates."""

    async def get_by_id(self, contract_id: UUID) -> Contract | None:
        """Retrieve a contract by ID."""
        ...

    async def get_by_id_for_update(self, contract_id: UUID) -> Contract | None:
        """Retrieve and lock a contract row using SELECT ... FOR UPDATE."""
        ...

    async def get_by_number(self, contract_number: str) -> Contract | None:
        """Retrieve a contract by normalized contract number."""
        ...

    async def list_all(self) -> list[Contract]:
        """List all contracts."""
        ...

    async def add(self, contract: Contract) -> None:
        """Persist a new contract."""
        ...

    async def save(self, contract: Contract) -> None:
        """Persist state changes on an existing contract."""
        ...
