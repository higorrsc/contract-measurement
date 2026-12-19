"""Exact monetary value object backed by Decimal."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Self

from src._shared.domain._decimal import parse_exact_decimal
from src._shared.domain.exceptions import DomainValidationError

_CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Money:
    """Immutable monetary value quantized to two decimal places."""

    amount: Decimal

    def __post_init__(self) -> None:
        """Validate and quantize monetary amount without floating-point drift."""
        decimal_value = parse_exact_decimal(self.amount, "Money")
        quantized = decimal_value.quantize(_CENT, rounding=ROUND_HALF_UP)
        object.__setattr__(self, "amount", quantized)

    @classmethod
    def zero(cls) -> Self:
        """Return a zero-valued Money instance."""
        return cls(Decimal("0.00"))

    @classmethod
    def from_value(cls, value: Decimal | int | str) -> Self:
        """Construct Money from an exact Decimal, int, or decimal string."""
        return cls(parse_exact_decimal(value, "Money"))

    def __add__(self, other: Self) -> Self:
        """Add two Money values."""
        return type(self)(self.amount + other.amount)

    def __sub__(self, other: Self) -> Self:
        """Subtract another Money value from this one."""
        return type(self)(self.amount - other.amount)

    def __lt__(self, other: Self) -> bool:
        """Compare whether this Money amount is less than another."""
        return self.amount < other.amount

    def __le__(self, other: Self) -> bool:
        """Compare whether this Money amount is less than or equal to another."""
        return self.amount <= other.amount

    def __gt__(self, other: Self) -> bool:
        """Compare whether this Money amount is greater than another."""
        return self.amount > other.amount

    def __ge__(self, other: Self) -> bool:
        """Compare whether this Money amount is greater than or equal to another."""
        return self.amount >= other.amount

    def is_zero(self) -> bool:
        """Return True when amount equals 0.00."""
        return self.amount == Decimal("0.00")

    def is_negative(self) -> bool:
        """Return True when amount is strictly less than 0.00."""
        return self.amount < Decimal("0.00")

    def is_positive(self) -> bool:
        """Return True when amount is strictly greater than 0.00."""
        return self.amount > Decimal("0.00")

    def to_cents(self) -> int:
        """Return the exact integer number of cents."""
        return int((self.amount * 100).to_integral_exact())

    @classmethod
    def from_cents(cls, cents: int) -> Self:
        """Construct Money from an integer number of cents."""
        if isinstance(cents, bool):
            raise DomainValidationError("Cents cannot be constructed from bool.")
        return cls(Decimal(cents) / Decimal(100))

    def as_str(self) -> str:
        """Serialize amount as a fixed two-decimal-place string."""
        return f"{self.amount:.2f}"
