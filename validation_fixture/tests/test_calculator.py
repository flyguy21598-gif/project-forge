"""Validation tests containing BOTH passing tests and deliberately failing tests."""

import pytest

from src.calculator import add, divide, multiply, subtract


def test_add_passing():
    assert add(2, 3) == 5


def test_multiply_passing():
    assert multiply(4, 5) == 20


def test_divide_by_zero_raises_passing():
    with pytest.raises(ValueError):
        divide(10, 0)


def test_subtract_deliberate_assertion_failure():
    # Deliberate assertion failure to verify Test Lab detection & categorization
    assert subtract(10, 4) == 999


def test_runtime_type_error_deliberate_failure():
    # Deliberate TypeError to verify failure categorization
    assert add("not-a-number", 5) == 5  # type: ignore[arg-type]
