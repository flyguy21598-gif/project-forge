# Architecture Report — validation_fixture

- **Run ID:** `forge-20261223T032108Z-cc3ded02`
- **Fingerprint:** `1eeb8a9e844721764748fa8001bf23f14740da65aca6bd0edc32cec42c391715`

## Top-Level Structural Layout

| Directory / Root | File Count |
| --- | ---: |
| `src` | 7 |
| `(root)` | 3 |
| `config` | 2 |
| `tests` | 2 |

## Build & Execution Entry Points

| Path | Kind | Description |
| --- | --- | --- |
| None | - | - |

## Technology Stack

- **Flask** (Backend Web Framework) — evidence: requirements.txt
- **Pytest** (Testing Framework) — evidence: tests/test_calculator.py

## Maintainability, Complexity & Structural Findings (24)

- **[MEDIUM]** `src/duplicated_a.py:5` — Duplicated code block (14 normalized lines across 2 locations) (confirmed)
- **[MEDIUM]** `src/perf_and_dead.py:14` — Unreachable code after `return` in src/perf_and_dead.py (confirmed)
- **[MEDIUM]** `src/perf_and_dead.py:23` — Deeply nested loop (depth 3) in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/app.py:9` — Unused import `nonexistent_phantom_library_xyz` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:10` — Unused imported symbol `missing_helper` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:13` — Potentially unused function `get_user_by_name()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:20` — Potentially unused function `run_admin_diagnostic()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:26` — Potentially unused function `evaluate_expression()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:31` — Potentially unused function `load_untrusted_yaml()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:36` — Potentially unused function `read_uploaded_file()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:44` — Potentially unused function `hash_user_password()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:49` — Potentially unused function `parse_with_bare_except()` in src/app.py (static_indicator)
- **[LOW]** `src/app.py:56` — Potentially unused function `validate_model_name()` in src/app.py (static_indicator)
- **[LOW]** `src/calculator.py:22` — Potentially unused function `untested_power()` in src/calculator.py (static_indicator)
- **[LOW]** `src/duplicated_a.py:4` — Potentially unused function `normalize_invoice_records_a()` in src/duplicated_a.py (static_indicator)
- **[LOW]** `src/duplicated_b.py:4` — Potentially unused function `normalize_invoice_records_b()` in src/duplicated_b.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:3` — Unused import `json` in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:7` — Potentially unused function `append_audit_entry()` in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:12` — Potentially unused function `unreachable_example()` in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:18` — Potentially unused function `triple_nested_search()` in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:22` — `re.compile()` invoked inside a loop in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:25` — String concatenation (`+=`) inside loop in src/perf_and_dead.py (static_indicator)
- **[LOW]** `src/perf_and_dead.py:29` — Potentially unused function `orphan_helper_never_called()` in src/perf_and_dead.py (static_indicator)
- **[LOW]** `tests/test_broken_import.py:5` — Unused import `definitely_nonexistent_module_for_forge_validation` in tests/test_broken_import.py (static_indicator)
