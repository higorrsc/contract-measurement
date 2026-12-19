"""Exact percentage value object bounded between 0.00 and 100.00."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Self

from src._shared.domain._decimal import parse_exact_decimal
from src._shared.domain.exceptions import DomainValidationError

_SCALE = Decimal("0.01")
_MIN_PERCENTAGE = Decimal("0.00")
_MAX_PERCENTAGE = Decimal("100.00")


@dataclass(frozen=True, slots=True)
class Percentage:
    """Immutable percentage value in the inclusive range [0.00, 100.00]."""

    value: Decimal

    def __post_init__(self) -> None:
        """Validate bounds and quantize percentage to two decimal places."""
        decimal_value = parse_exact_decimal(self.value, "Percentage")
        quantized = decimal_value.quantize(_SCALE, rounding=ROUND_HALF_UP)
        if quantized < _MIN_PERCENTAGE or quantized > _MAX_PERCENTAGE:
            raise DomainValidationError(
                f"Percentage must be between 0.00 and 100.00, got {quantized}."
            )

        object.__setattr__(self, "value", quantized)

    @classmethod
    def from_value(cls, value: Decimal | int | str) -> Self:
        """Construct Percentage from an exact Decimal, int, or decimal string."""
        return cls(parse_exact_decimal(value, "Percentage"))

    def as_ratio(self) -> Decimal:
        """Return the percentage as a decimal ratio in [0, 1]."""
        return self.value / _MAX_PERCENTAGE

    def as_str(self) -> str:
        """Serialize percentage as a fixed two-decimal-place string."""
        return f"{self.value:.2f}"
