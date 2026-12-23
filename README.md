# PROJECT FORGE

**100% Free, Local-First Software Engineering Automation Platform (MIT License)**

[![CI](https://github.com/flyguy21598-gif/project-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/flyguy21598-gif/project-forge/actions/workflows/ci.yml)
[![Forge Self-Inspection](https://github.com/flyguy21598-gif/project-forge/actions/workflows/forge-dogfood.yml/badge.svg)](https://github.com/flyguy21598-gif/project-forge/actions/workflows/forge-dogfood.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)
![Local-First: 0 Cloud Deps](https://img.shields.io/badge/Local--First-Zero%20Cloud%20%2F%20Zero%20Paid%20APIs-2E7D32.svg)
![SARIF 2.1.0](https://img.shields.io/badge/SARIF-2.1.0%20GitHub%20Code%20Scanning-1F6FEB.svg)

**[Live Showcase &amp; Docs](https://flyguy21598-gif.github.io/project-forge/)** · **[v1.0.0 Release](https://github.com/flyguy21598-gif/project-forge/releases/tag/v1.0.0)** · **[Discussions](https://github.com/flyguy21598-gif/project-forge/discussions)**

Inspect any local repository in ~2–3 seconds with **evidence-based AST diagnostics**, **redacted static security analysis**, a **consent-gated pytest testing laboratory**, **7 auto-generated Markdown engineering reports**, **SARIF 2.1.0 / JSON / CSV exports**, and **SQLite run-to-run verification** proving whether issues were actually fixed.

> **Completely free forever.** No accounts, no subscriptions, no telemetry, no paid API keys, and no source code ever leaves your machine.

---

## Dashboard Preview (Real Captured Runs)

![PROJECT FORGE Overview Dashboard](docs/assets/dashboard-overview.png)

<details>
<summary>View Code Diagnostics &amp; Consent-Gated Testing Laboratory Screenshots</summary>

![Code Diagnostics View](docs/assets/dashboard-diagnostics.png)
![Testing Laboratory View](docs/assets/dashboard-testlab.png)
![History & Run Comparison View](docs/assets/dashboard-history-compare.png)

</details>

---

## Why Developers Use PROJECT FORGE

| Need | Typical Ad-Hoc Workflow | PROJECT FORGE |
| --- | --- | --- |
| Full repo inventory, deps, duplication & SHA-256 fingerprint | 4–5 separate scripts | Single pass (`~2s`) |
| Actionable diagnostics with fix & verification steps | Scattered linter warnings | 6 mandatory evidence fields (`confirmed` vs `static_indicator`) |
| Safe test execution on unfamiliar repos | Running `pytest` blindly | Static discovery first + explicit consent gate + isolated timeout subprocess + re-run failed only |
| Static security audit | Raw secret leaks in terminal logs | Redacted evidence, CWE/OWASP tags, offline CVE checks, honest non-pentest disclaimer |
| Proving fixes actually worked | Manual side-by-side comparison | SQLite history + one-click `Reproduce` + `Compare Runs` delta (resolved / persisting / new) |
| CI / GitHub Security integration | Custom glue scripts | Native `--fail-on` CI gate + SARIF 2.1.0 export + drop-in `action.yml` |

---

## 30-Second Quick Start

### Option 1: Docker (Zero-Clone via GitHub Container Registry)

```bash
docker run --rm -p 127.0.0.1:8765:8765 \
  -v "$(pwd):/repos/workspace:ro" \
  ghcr.io/flyguy21598-gif/project-forge:latest
```

Or with Docker Compose from source:

```bash
FORGE_REPOS_DIR=/path/to/your/code docker compose up --build
```

### Option 2: Direct `pip install` from GitHub Releases (CLI + API)

```bash
pip install https://github.com/flyguy21598-gif/project-forge/releases/download/v1.0.0/project_forge-1.0.0-py3-none-any.whl
forge inspect . --fail-on high --sarif-out forge-results.sarif
```

### Option 3: One-Command Local Startup (Full Web Dashboard + API)

```bash
./start.sh
```

`start.sh` automatically creates `.venv`, installs pinned dependencies, builds the React/TypeScript frontend if needed, initializes SQLite storage (`.forge_data/forge.db`), and starts the dashboard & REST API at `http://127.0.0.1:8765` (OpenAPI docs at `/docs`).

### Option 4: CLI Only (Terminal / CI)

```bash
# Static inspection + generate 7 Markdown reports + JSON/CSV/SARIF exports
.venv/bin/forge inspect /path/to/repo --output-dir ./forge-out

# Static inspection + CI quality gate (exits code 2 on critical/high findings)
.venv/bin/forge inspect /path/to/repo --fail-on high --sarif-out forge.sarif

# Inspect AND execute discovered tests with explicit user confirmation
.venv/bin/forge inspect /path/to/repo --run-tests --confirm-test-execution

# Reproduce a previous run & verify which findings were resolved
.venv/bin/forge list
.venv/bin/forge reproduce <RUN_ID>
.venv/bin/forge compare <BASE_RUN_ID> <TARGET_RUN_ID>

# Export JSON, SARIF 2.1.0, or CSV (diagnostics | security | tests | inventory | operations)
.venv/bin/forge export <RUN_ID> --format sarif --out forge.sarif
.venv/bin/forge export <RUN_ID> --format csv --dataset diagnostics --out diagnostics.csv
```

### Option 5: Drop-In GitHub Action (GitHub Code Scanning)

```yaml
name: Project Forge Code & Security Scan
on: [push, pull_request]

jobs:
  forge:
    runs-on: ubuntu-latest
    permissions:
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: flyguy21598-gif/project-forge@v1
        with:
          path: "."
          fail-on: "critical"
          sarif-output: "forge-results.sarif"
      - uses: github/codeql-action/upload-sarif@v3
        if: always()
        with:
          sarif_file: forge-results.sarif
```

### Option 6: `pre-commit` Hook

```yaml
repos:
  - repo: https://github.com/flyguy21598-gif/project-forge
    rev: v1.0.0
    hooks:
      - id: project-forge-inspect
```

---

## Core Modules

| Module | Capability | Source |
| --- | --- | --- |
| **A — Repository Intelligence** | Languages, frameworks, dependencies, configs, entry points, missing docs, suspicious/unused files, code duplication, SHA-256 fingerprint | [`repository.py`](backend/forge/analyzers/repository.py) |
| **B — Automated Code Diagnostics** | Python AST + JSON/JSONC/TOML/YAML/INI syntax, broken imports, dependency conflicts, runtime hazards, complexity, dead code, error handling, coverage gaps, perf bottlenecks | [`diagnostics.py`](backend/forge/analyzers/diagnostics.py) |
| **C — Testing Laboratory** | Safe test discovery, explicit consent gate, isolated subprocess with timeout, failure categorization, targeted failed-test re-runs, missing-test recommendations | [`lab.py`](backend/forge/testing/lab.py) |
| **D — Static Security Inspection** | Redacted credentials/keys, unsafe configs, offline CVE advisories, SQL/eval/deserialization/XSS indicators, `shell=True`, weak auth/cookies, explicit non-pentest disclaimer | [`security.py`](backend/forge/analyzers/security.py) |
| **E — Engineering Time Savings** | Wall-clock telemetry per operation vs transparent, user-adjustable manual baseline minutes | [`time_savings.py`](backend/forge/metrics/time_savings.py) |
| **F — Documentation Generator** | Auto-generates `README.md`, `PROJECT_INVENTORY.md`, `ARCHITECTURE_REPORT.md`, `SECURITY_REPORT.md`, `TEST_REPORT.md`, `DEPENDENCY_REPORT.md`, `ENGINEERING_SUMMARY.md` with SHA-256 checksums | [`docs_generator.py`](backend/forge/reporting/docs_generator.py) |
| **G — Reproducibility & Exports** | Run IDs, tool/env snapshots, JSON, 5 CSV datasets, SARIF 2.1.0, one-click reproduction, and run comparison with environmental diffing | [`exporter.py`](backend/forge/reporting/exporter.py) |
| **H — Web Dashboard** | React + TypeScript + Vite SPA backed by FastAPI and SQLite WAL persistence | [`frontend/`](frontend/) |

---

## Verification & Automated Tests

```bash
./run-tests.sh
```

Includes an independent [`validation_fixture/`](validation_fixture/) repository with deliberately planted syntax errors, broken imports, missing/vulnerable dependencies, broken JSON config, duplicated code, security indicators, passing tests, and failing tests, plus self-analysis against PROJECT FORGE's own codebase.

---

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Layered system design & SQLite schema
- [`docs/ACCEPTANCE_LEDGER.md`](docs/ACCEPTANCE_LEDGER.md) — Evidence-backed verification ledger
- [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — Honest technical scope & limitations
- [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) — Step-by-step independent reproduction guide
- [`RELEASE_NOTES.md`](RELEASE_NOTES.md) — v1.0.0 release notes & defects fixed
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Open-source contributor guide
- [`marketing/OPEN_SOURCE_LAUNCH_KIT.md`](marketing/OPEN_SOURCE_LAUNCH_KIT.md) — Free community launch copy (Show HN, Reddit, Dev.to, Awesome Lists)
