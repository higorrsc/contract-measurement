"""Unit tests for the Percentage value object."""

from decimal import Decimal

import pytest

from src._shared.domain.exceptions import DomainValidationError
from src._shared.domain.percentage import Percentage


def test_should_accept_valid_percentage_boundaries() -> None:
    zero = Percentage.from_value("0")
    hundred = Percentage.from_value(100)
    half = Percentage.from_value("33.335")

    assert zero.value == Decimal("0.00")
    assert hundred.value == Decimal("100.00")
    assert half.value == Decimal("33.34")
    assert hundred.as_ratio() == Decimal("1")
    assert half.as_str() == "33.34"


@pytest.mark.parametrize("out_of_bounds", ["-0.01", "100.01", -1, 101])
def test_should_reject_out_of_bounds_percentage(out_of_bounds: int | str) -> None:
    with pytest.raises(DomainValidationError):
        Percentage.from_value(out_of_bounds)


@pytest.mark.parametrize("invalid_input", [12.5, True, False, "NaN", "invalid"])
def test_should_reject_float_bool_and_invalid_percentage(
    invalid_input: object,
) -> None:
    with pytest.raises(DomainValidationError):
        Percentage.from_value(invalid_input)  # type: ignore[arg-type]
