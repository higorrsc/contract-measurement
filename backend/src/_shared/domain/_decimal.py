"""Internal helper for exact Decimal parsing without float or bool inputs."""

from decimal import Decimal, InvalidOperation

from src._shared.domain.exceptions import DomainValidationError


def parse_exact_decimal(raw: object, label: str) -> Decimal:
    """Parse an exact finite Decimal, rejecting bool, float, and non-finite inputs."""
    if isinstance(raw, (bool, float)):
        raise DomainValidationError(
            f"{label} cannot be constructed from bool or float; "
            "use Decimal, int, or str."
        )
    try:
        value = raw if isinstance(raw, Decimal) else Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise DomainValidationError(f"Invalid {label.lower()} value: {raw!r}") from exc

    if not value.is_finite():
        raise DomainValidationError(f"{label} value must be finite.")
    return value
