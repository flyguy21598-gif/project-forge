"""Module with deliberate dead code, mutable default, division by zero, and performance indicators."""

import json  # deliberately unused import
import re


def append_audit_entry(entry: str, bucket: list[str] = []) -> list[str]:
    bucket.append(entry)
    return bucket


def unreachable_example(x: int) -> int:
    return x * 2
    never_runs = x + 10
    return never_runs


def triple_nested_search(matrix_a: list[int], matrix_b: list[int], matrix_c: list[int]) -> str:
    report = ""
    for a in matrix_a:
        for b in matrix_b:
            pattern = re.compile(r"\d+")
            for c in matrix_c:
                if pattern.match(str(a + b + c)):
                    report += f"{a}-{b}-{c},"
    return report


def orphan_helper_never_called(flag_a: bool, flag_b: bool, x: int) -> int:
    if flag_a and flag_b and x > 0:
        return x / 0
    return 0
