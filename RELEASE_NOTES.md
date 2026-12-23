# Release Notes — PROJECT FORGE v1.0.0

**Release Date:** 2026-12-23

## Delivered Capabilities

- **Repository Intelligence (Module A):** Recursive gitignore-aware file scanner, language statistics, framework detection, manifest parsing (`requirements*.txt`, `pyproject.toml`, `package.json`, `go.mod`), entry point detection, missing documentation analysis, suspicious/unused file flagging, sliding-window code duplication detection, and deterministic SHA-256 project fingerprinting.
- **Automated Code Diagnostics (Module B):** Python AST diagnostics and multi-format configuration validation (JSON, JSONC for `tsconfig*.json`, TOML, YAML, INI) reporting syntax errors, broken local/third-party imports, dependency inconsistencies, runtime risks, duplication, cyclomatic complexity, dead code, missing error handling, test coverage gaps, and performance bottlenecks with 6 required evidence fields per finding.
- **Automated Testing Laboratory (Module C):** Safe static test discovery, explicit untrusted-code execution consent gate, isolated subprocess execution (`--rootdir`, temporary config isolation, configurable timeouts), JUnit XML parsing, structured failure categorization, targeted failed-test re-runs, and missing test recommendations.
- **Static Security Inspection (Module D):** Redacted secret and API key scanning, unsafe configuration detection, embedded offline CVE advisory matching, SQL/code/deserialization/XSS injection indicators, unsafe file operations, insecure subprocess detection, weak auth/crypto checks, and explicit non-pentest scope disclaimers.
- **Engineering Time Savings (Module E):** Per-operation wall-clock measurement against transparent, user-adjustable manual baselines with SQLite persistence.
- **Automatic Documentation Generator (Module F):** Evidence-based generation of 7 Markdown documents (`README.md`, `PROJECT_INVENTORY.md`, `ARCHITECTURE_REPORT.md`, `SECURITY_REPORT.md`, `TEST_REPORT.md`, `DEPENDENCY_REPORT.md`, `ENGINEERING_SUMMARY.md`) with SHA-256 checksums.
- **Reproducibility & Verification Engine (Module G):** Unique run IDs, environment & tool version snapshots, JSON and 5-dataset CSV exports, one-click run reproduction, and run-to-run verification proving resolved/persisting/newly introduced findings and documenting environmental differences.
- **React + TypeScript Dashboard (Module H):** Full web workbench served directly by FastAPI with directory browser, filtering, interactive test execution gate, baseline editor, report reader, and comparison views.
- **CLI & Packaging (Module I):** Installable `forge` CLI, pinned dependencies, `./start.sh`, `./run-tests.sh`, `Makefile`, and `forge.example.json`.

## Defects Identified & Fixed During Verification

1. **Nested repository pytest rootdir leakage (`backend/forge/testing/lab.py`):** Fixed pytest inheriting a parent directory's `pyproject.toml` by passing `--rootdir=<repo>` and an isolated empty config when the target repo has no local pytest config, plus normalizing JUnit XML file paths so targeted failed-test re-runs resolve reliably.
2. **Failure categorization precedence (`backend/forge/testing/lab.py`):** Fixed `TypeError` raised inside an `assert` line being misclassified as `assertion_failure` by prioritizing explicit runtime exception matches before generic `assert` matching.
3. **JSONC configuration false positives (`backend/forge/analyzers/diagnostics.py`):** Added JSONC comment/trailing-comma stripping for `tsconfig*.json` / `jsconfig*.json` while preserving strict JSON validation for standard `.json` files.
4. **Wildcard CORS dict syntax (`backend/forge/analyzers/security.py`):** Expanded regex to detect both keyword-argument (`allow_origins=["*"]`) and dict/JSON (`"allow_origins": ["*"]`) styles.
5. **Cyclomatic complexity double-counting (`backend/forge/analyzers/diagnostics.py`):** Excluded nested function/class bodies from enclosing function complexity and exempted test functions from complexity noise.
6. **Frontend HTTP error body parsing (`frontend/src/api.ts`):** Fixed `Response` body stream double-read (`res.json()` followed by `res.text()`) on non-JSON error responses by reading `res.text()` once before attempting `JSON.parse`.
