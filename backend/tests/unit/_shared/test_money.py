"""Unit tests for the Money value object."""

from decimal import Decimal

import pytest

from src._shared.domain.exceptions import DomainValidationError
from src._shared.domain.money import Money


def test_should_quantize_money_with_round_half_up() -> None:
    assert Money.from_value("10.005").amount == Decimal("10.01")
    assert Money.from_value("10.004").amount == Decimal("10.00")
    assert Money.from_value(25).as_str() == "25.00"
    assert Money.zero().is_zero() is True


def test_should_support_exact_arithmetic_and_cents_conversion() -> None:
    a = Money.from_value("100.10")
    b = Money.from_value("0.20")
    total = a + b
    diff = total - Money.from_value("50.00")

    assert total == Money.from_value("100.30")
    assert diff == Money.from_value("50.30")
    assert total.to_cents() == 10030
    assert Money.from_cents(10030) == total
    assert a > b
    assert b < a


@pytest.mark.parametrize("invalid_input", [10.5, 0.0, True, False])
def test_should_reject_float_and_bool_in_money(invalid_input: object) -> None:
    with pytest.raises(DomainValidationError):
        Money(invalid_input)  # type: ignore[arg-type]

    with pytest.raises(DomainValidationError):
        Money.from_value(invalid_input)  # type: ignore[arg-type]


@pytest.mark.parametrize("invalid_str", ["", "abc", "NaN", "Infinity", "-Infinity"])
def test_should_reject_non_finite_or_malformed_money(invalid_str: str) -> None:
    with pytest.raises(DomainValidationError):
        Money.from_value(invalid_str)


def test_should_reject_bool_in_from_cents() -> None:
    with pytest.raises(DomainValidationError):
        Money.from_cents(True)
