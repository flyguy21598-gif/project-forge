# Test Laboratory Report — validation_fixture

- **Run ID:** `forge-20261223T032108Z-cc3ded02`
- **Discovered Frameworks:** pytest
- **Discovered Test Files (2):** `tests/test_broken_import.py`, `tests/test_calculator.py`

## Execution Summary

| Field | Value |
| --- | --- |
| Execution Status | Executed (`pytest`) |
| Command | `/home/antigravity/project-forge/.venv/bin/python3 -m pytest --rootdir=/home/antigravity/project-forge/validation_fixture --junitxml=/tmp/forge_pytest_k37eix5b/junit.xml -v --tb=short -o addopts= --continue-on-collection-errors -c /tmp/forge_pytest_k37eix5b/empty_pytest.ini tests/test_broken_import.py tests/test_calculator.py` |
| Return Code | `1` |
| Timed Out | `False` (limit: 120s) |
| Duration | 499.52 ms |
| Total Run | 6 |
| Passed | 3 |
| Failed | 3 |
| Errors | 0 |
| Skipped | 0 |

## Failure Categorization

- `assertion_failure`: 1
- `import_error`: 1
- `type_or_value_error`: 1

## Failing / Errored Test Cases (3)

- **`tests/test_broken_import.py::test_broken_import_failure`** (`failed`, category: `import_error`): ModuleNotFoundError: No module named 'definitely_nonexistent_module_for_forge_validation'
- **`tests/test_calculator.py::test_subtract_deliberate_assertion_failure`** (`failed`, category: `assertion_failure`): assert 6 == 999
 +  where 6 = subtract(10, 4)
- **`tests/test_calculator.py::test_runtime_type_error_deliberate_failure`** (`failed`, category: `type_or_value_error`): TypeError: can only concatenate str (not "int") to str

## Missing Test Recommendations (6)

- `src/app.py` -> suggested `tests/test_app.py`: Module defines 8 public symbol(s) with no matching test file or test import. (symbols: get_user_by_name, run_admin_diagnostic, evaluate_expression, load_untrusted_yaml, read_uploaded_file)
- `src/broken_syntax.py` -> suggested `tests/test_broken_syntax.py`: File currently has a SyntaxError; fix syntax first, then add unit tests.
- `src/calculator.py` -> suggested `tests/test_calculator.py`: 1 public symbol(s) in `src/calculator.py` are not referenced by existing tests. (symbols: untested_power)
- `src/duplicated_a.py` -> suggested `tests/test_duplicated_a.py`: Module defines 1 public symbol(s) with no matching test file or test import. (symbols: normalize_invoice_records_a)
- `src/duplicated_b.py` -> suggested `tests/test_duplicated_b.py`: Module defines 1 public symbol(s) with no matching test file or test import. (symbols: normalize_invoice_records_b)
- `src/perf_and_dead.py` -> suggested `tests/test_perf_and_dead.py`: Module defines 4 public symbol(s) with no matching test file or test import. (symbols: append_audit_entry, unreachable_example, triple_nested_search, orphan_helper_never_called)
