"""Clean working module used by both passing and deliberately failing validation tests."""


def add(a: float, b: float) -> float:
    return a + b


def multiply(a: float, b: float) -> float:
    return a * b


def subtract(a: float, b: float) -> float:
    return a - b


def divide(a: float, b: float) -> float:
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


def untested_power(base: float, exp: int) -> float:
    """Deliberately left untested to verify missing-test recommendations."""
    return base ** exp
