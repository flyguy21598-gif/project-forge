# Architecture Report — project-forge

- **Run ID:** `forge-20261223T032111Z-0eed5bce`
- **Fingerprint:** `d8d6365b623ee7ad423ea99f3c7a96801cb3e9407f63321ebfa1e74a34dd67f9`

## Top-Level Structural Layout

| Directory / Root | File Count |
| --- | ---: |
| `backend` | 29 |
| `frontend` | 28 |
| `evidence` | 16 |
| `validation_fixture` | 14 |
| `tests` | 10 |
| `(root)` | 9 |

## Build & Execution Entry Points

| Path | Kind | Description |
| --- | --- | --- |
| `pyproject.toml` | cli_script | Python CLI entry point `forge` -> `forge.cli:main` |
| `frontend/package.json` | npm_script | npm script `dev`: `vite` |
| `frontend/package.json` | npm_script | npm script `build`: `tsc -b && vite build` |
| `frontend/package.json` | npm_script | npm script `preview`: `vite preview` |
| `Makefile` | build_script | Makefile automation entry point |
| `run-tests.sh` | shell_script | Top-level shell automation script (run-tests.sh) |
| `start.sh` | shell_script | Top-level shell automation script (start.sh) |
| `backend/forge/__main__.py` | python_module_main | Python package runnable via `python -m <package>` |
| `backend/forge/cli.py` | python_script_main | Executable Python script with `__main__` guard |
| `backend/forge/api/app.py` | web_app_factory | Python WSGI/ASGI web application entry module |

## Technology Stack

- **FastAPI** (Backend Web Framework) — evidence: pyproject.toml, requirements.txt
- **Flask** (Backend Web Framework) — evidence: validation_fixture/requirements.txt
- **Pydantic** (Data Validation) — evidence: pyproject.toml, requirements.txt
- **Pytest** (Testing Framework) — evidence: pyproject.toml, requirements-dev.txt
- **React** (Frontend UI Library) — evidence: frontend/package.json
- **Vite** (Frontend Build Tool) — evidence: frontend/package.json
- **TypeScript** (Typed JavaScript) — evidence: frontend/package.json

## Maintainability, Complexity & Structural Findings (152)

- **[HIGH]** `backend/forge/analyzers/diagnostics.py:155` — High cyclomatic complexity (19) in `_strip_jsonc()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/diagnostics.py:195` — High cyclomatic complexity (20) in `_check_config_files()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/diagnostics.py:410` — High cyclomatic complexity (102) in `_check_python_ast_diagnostics()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/diagnostics.py:983` — High cyclomatic complexity (39) in `_check_perf_and_io_patterns()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:263` — High cyclomatic complexity (21) in `_parse_pyproject_toml()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:412` — High cyclomatic complexity (27) in `_detect_frameworks()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:585` — High cyclomatic complexity (20) in `_detect_missing_documentation()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:663` — High cyclomatic complexity (28) in `_detect_suspicious_and_unused_files()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:763` — High cyclomatic complexity (34) in `_detect_duplicated_blocks()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/repository.py:879` — High cyclomatic complexity (25) in `analyze_repository()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/security.py:256` — High cyclomatic complexity (20) in `_check_text_patterns()` (static_indicator)
- **[HIGH]** `backend/forge/analyzers/security.py:453` — High cyclomatic complexity (58) in `_check_python_ast_security()` (static_indicator)
- **[HIGH]** `backend/forge/api/app.py:75` — High cyclomatic complexity (43) in `create_app()` (static_indicator)
- **[HIGH]** `backend/forge/cli.py:91` — High cyclomatic complexity (21) in `main()` (static_indicator)
- **[HIGH]** `backend/forge/testing/lab.py:58` — High cyclomatic complexity (24) in `_generate_missing_test_recommendations()` (static_indicator)
- **[HIGH]** `backend/forge/testing/lab.py:136` — High cyclomatic complexity (26) in `discover_tests()` (static_indicator)
- **[HIGH]** `backend/forge/testing/lab.py:223` — High cyclomatic complexity (22) in `_parse_junit_xml()` (static_indicator)
- **[HIGH]** `backend/forge/testing/lab.py:407` — High cyclomatic complexity (26) in `_execute_pytest()` (static_indicator)
- **[HIGH]** `tests/test_api_and_cli.py:13` — High cyclomatic complexity (34) in `test_api_full_lifecycle()` (static_indicator)
- **[HIGH]** `tests/test_diagnostics.py:12` — High cyclomatic complexity (52) in `test_diagnostics_detects_all_planted_fixture_defects()` (static_indicator)
- **[HIGH]** `tests/test_repository_intelligence.py:13` — High cyclomatic complexity (27) in `test_inventory_validation_fixture()` (static_indicator)
- **[HIGH]** `tests/test_security.py:12` — High cyclomatic complexity (28) in `test_security_inspection_detects_all_planted_indicators()` (static_indicator)
- **[HIGH]** `tests/test_self_analysis.py:11` — High cyclomatic complexity (20) in `test_project_forge_self_analysis()` (static_indicator)
- **[MEDIUM]** `backend/forge/analyzers/diagnostics.py:108` — Deeply nested loop (depth 3) in backend/forge/analyzers/diagnostics.py (static_indicator)
- **[MEDIUM]** `backend/forge/analyzers/diagnostics.py:305` — High cyclomatic complexity (13) in `_check_dependency_consistency()` (static_indicator)
