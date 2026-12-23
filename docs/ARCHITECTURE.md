# System Architecture — PROJECT FORGE

PROJECT FORGE enforces strict separation of concerns across six layers:

```text
project-forge/
├── backend/forge/
│   ├── models.py               # Pydantic v2 domain models & enums
│   ├── config.py               # AnalysisConfig, ManualBaselineConfig, AppSettings
│   ├── logging_config.py       # Structured JSON & text logging
│   ├── analyzers/              # Pure static analysis (no disk mutation, no code execution)
│   │   ├── repository.py       # Module A — Repository Intelligence
│   │   ├── diagnostics.py      # Module B — Automated Code Diagnostics
│   │   └── security.py         # Module D — Static Security Inspection
│   ├── testing/
│   │   └── lab.py              # Module C — Safe discovery & consent-gated subprocess execution
│   ├── metrics/
│   │   └── time_savings.py     # Module E — Operation telemetry & adjustable manual baseline
│   ├── reporting/
│   │   ├── docs_generator.py   # Module F — 7 evidence-based Markdown documents + SHA-256
│   │   └── exporter.py         # Module G — Tool env capture, JSON/CSV exports, RunComparison
│   ├── storage/
│   │   └── sqlite_store.py     # SQLite WAL persistence (runs, findings, security, operations, settings)
│   ├── engine/
│   │   └── orchestrator.py     # End-to-end pipeline coordinator
│   ├── api/
│   │   └── app.py              # FastAPI REST API + built SPA static file serving
│   └── cli.py                  # Full CLI (`forge serve|inspect|list|reproduce|compare|export`)
├── frontend/                   # Module H — React 19 + TypeScript + Vite + Vanilla CSS
├── validation_fixture/         # Independent repository with deliberately planted defects & tests
├── tests/                      # 25 automated pytest unit, integration, API, CLI & self-analysis tests
└── evidence/                   # Actual CLI, test, restart-persistence, and Playwright E2E logs
```

## SQLite Persistence Schema

The local SQLite database (WAL mode, `PRAGMA foreign_keys=ON`) stores:
- `runs`: Indexed run metadata (`run_id`, `repo_path`, `project_fingerprint`, counts, timings, `reproduced_from_run_id`) plus full serialized `RunRecord` JSON payload.
- `diagnostic_findings`: Normalized relational rows per run (`ON DELETE CASCADE`).
- `security_findings`: Normalized relational rows per run (`ON DELETE CASCADE`).
- `operations`: Per-stage execution telemetry and time-savings rows (`ON DELETE CASCADE`).
- `settings`: Persisted user preferences (custom `ManualBaselineConfig`).

## Execution Safety Boundary

Static inspection (`POST /api/runs` with default config) NEVER imports or executes target repository code. Test execution (`POST /api/runs/{run_id}/tests` or `forge inspect --run-tests`) is strictly gated on `user_confirmed_test_execution=True`, executes in an isolated subprocess with `shell=False` and an enforced timeout, and records exit code, timeout status, stdout, stderr, and JUnit XML results.
