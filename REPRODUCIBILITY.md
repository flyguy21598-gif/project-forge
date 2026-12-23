# Reproducibility Guide — PROJECT FORGE

This document provides exact, repeatable instructions to install, build, test, run, and independently reproduce every reported result in PROJECT FORGE.

## 1. Environment Baseline Used for Verification

- **OS:** Linux (Ubuntu 24.04)
- **Python:** 3.12.16
- **Node.js / npm:** v22.23.5 / 12.2.2
- **Pinned Python Packages:** See `requirements.txt` and `requirements-dev.txt`
- **Pinned Frontend Packages:** See `frontend/package.json` and `frontend/package-lock.json`

## 2. Clean Installation & Build

```bash
cd /home/antigravity/project-forge

# Backend virtual environment
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install --no-deps -e .

# Frontend dependencies & production bundle
npm --prefix frontend install
npm --prefix frontend run build
```

## 3. Reproducing the Full Automated Test Suite

```bash
./run-tests.sh
```

Expected outcome:
- `tsc -b && vite build` exits with code `0` producing `frontend/dist/`.
- `pytest -v tests` executes **25 tests** and exits with code `0` (`25 passed`).

## 4. Reproducing Validation Fixture Inspection & Exports

```bash
.venv/bin/forge --db /tmp/repro_forge.db inspect ./validation_fixture \
  --run-tests --confirm-test-execution \
  --output-dir /tmp/repro_fixture_out
```

Expected verified detection counts against the unmodified `validation_fixture/`:
- **Files / Lines:** `14 files / 218 lines`
- **Project Fingerprint (SHA-256):** `1eeb8a9e844721764748fa8001bf23f14740da65aca6bd0edc32cec42c391715`
- **Diagnostics:** `39` findings (including `DIAG-SYNTAX-001`, `DIAG-IMPORT-001`, `DIAG-DEP-001`, `DIAG-DEP-003`, `DIAG-CONFIG-001`, `DIAG-DUP-001`, `DIAG-RUNTIME-001..003`, `DIAG-DEAD-001..003`, `DIAG-ERR-001`, `DIAG-PERF-001..003`, `DIAG-TESTCOV-001`)
- **Security:** `12` findings across `static_indicator`, `verified_configuration_defect`, and `advisory_match` (`CVE-2020-14343`, `CVE-2023-32681`)
- **Tests Executed:** `6` total (`3 passed`, `3 failed`: `assertion_failure`, `type_or_value_error`, `import_error`)
- **Generated Reports:** `7` Markdown reports + JSON bundle + 5 CSV datasets written to `/tmp/repro_fixture_out`.

## 5. Reproducing a Previous Run & Verifying Exact Determinism

```bash
# List stored runs to get <RUN_ID>
.venv/bin/forge --db /tmp/repro_forge.db list

# Reproduce using saved config snapshot
.venv/bin/forge --db /tmp/repro_forge.db reproduce <RUN_ID>

# Compare original run and reproduced run
.venv/bin/forge --db /tmp/repro_forge.db compare <RUN_ID_1> <RUN_ID_2>
```

Expected outcome:
- `Same Fingerprint: True`
- `Env Differences: 0`
- `Diagnostics Delta: resolved=0, persisting=39, new=0`
- `Security Delta: resolved=0, persisting=12, new=0`

## 6. Environmental Factors Affecting Exact Reproduction

When comparing runs across different machines or times, PROJECT FORGE automatically inspects and reports environmental differences that can prevent byte-for-byte identical reproduction:
1. `forge_version` changes (rule/threshold changes)
2. `python_version` changes (stdlib module set and AST parser differences)
3. `os_release` / platform differences
4. External test runner version changes (`pytest`, `node`, `npm`, `go`, `git`)
5. Analysis configuration snapshot differences (`min_duplicate_lines`, `max_function_lines`, `max_cyclomatic_complexity`, `run_tests`, `ignore_dirs`)
6. `project_fingerprint` changes (repository file edits between runs)
7. Note that wall-clock execution durations (`duration_ms`) and run timestamps naturally vary across executions and are never expected to match identically.
