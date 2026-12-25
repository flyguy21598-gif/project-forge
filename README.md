# PROJECT FORGE

**100% Free, Local-First Software Engineering Automation Platform (MIT License)**

[![CI](https://github.com/flyguy21598-gif/project-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/flyguy21598-gif/project-forge/actions/workflows/ci.yml)
[![Forge Self-Inspection](https://github.com/flyguy21598-gif/project-forge/actions/workflows/forge-dogfood.yml/badge.svg)](https://github.com/flyguy21598-gif/project-forge/actions/workflows/forge-dogfood.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)
![Local-First: 0 Cloud Deps](https://img.shields.io/badge/Local--First-Zero%20Cloud%20%2F%20Zero%20Paid%20APIs-2E7D32.svg)
![SARIF 2.1.0](https://img.shields.io/badge/SARIF-2.1.0%20GitHub%20Code%20Scanning-1F6FEB.svg)

**[Live Showcase &amp; Docs](https://flyguy21598-gif.github.io/project-forge/)** · **[v2.1.0 Release](https://github.com/flyguy21598-gif/project-forge/releases/tag/v2.1.0)** · **[How We Compare](docs/COMPARISON.md)** · **[Discussions](https://github.com/flyguy21598-gif/project-forge/discussions)**

Inspect any local repository in ~2–3 seconds with **evidence-based Python, TypeScript/JavaScript &amp; Go diagnostics**, **redacted static security analysis + offline OSV CVE importer**, a **consent-gated pytest / Node / Vitest / Jest / Go / Rust (`cargo test`) testing laboratory**, **7 auto-generated Markdown engineering reports**, **standalone offline HTML / SARIF 2.1.0 / JSON / CSV / SVG badge exports**, and **SQLite run-to-run PR Markdown verification** proving whether issues were actually fixed.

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

| Need | Typical Ad-Hoc Workflow | PROJECT FORGE v2.1 |
| --- | --- | --- |
| Full repo inventory, deps (`requirements.txt`, `pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`), duplication & SHA-256 fingerprint | 4–5 separate scripts | Single pass (`~2s`) + transparent 0–100 Health Score & SVG Badge |
| Actionable Python + JS/TS + Go diagnostics with fix & verification steps | Scattered linter warnings | 6 mandatory evidence fields (`confirmed` vs `static_indicator`) |
| Safe test execution on unfamiliar repos | Running tests blindly | Static discovery + explicit consent gate + isolated timeout subprocess (`pytest`, `node --test`, Vitest, Jest, `go test`, `cargo test`) + re-run failed only |
| Static security audit + offline CVE matching | Raw secret leaks / paid SaaS | Redacted evidence, CWE/OWASP tags, 29+ built-in CVEs + offline OSV JSON importer |
| Proving fixes actually worked | Manual side-by-side comparison | SQLite history + `Reproduce` + `Compare Runs` + one-click GitHub PR Markdown summary |
| Shareable reports & CI / GitHub Security integration | Custom glue scripts | Standalone zero-dependency offline HTML report + `--fail-on` CI gate + SARIF 2.1.0 + drop-in `action.yml` + `pre-commit` hook |

See **[docs/COMPARISON.md](docs/COMPARISON.md)** for an honest side-by-side comparison with SonarQube, Semgrep, Snyk, Ruff/Bandit/ESLint, and Cloud AI reviewers.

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
pip install https://github.com/flyguy21598-gif/project-forge/releases/download/v2.1.0/project_forge-2.1.0-py3-none-any.whl
forge inspect . --fail-on high --sarif-out forge-results.sarif
```

### Option 3: One-Command Local Startup (Full Web Dashboard + API)

```bash
./start.sh
```

`start.sh` automatically creates `.venv`, installs pinned dependencies, builds the React/TypeScript frontend if needed, initializes SQLite storage (`.forge_data/forge.db`), and starts the dashboard & REST API at `http://127.0.0.1:8765` (OpenAPI docs at `/docs`).

### Option 4: CLI Only (Terminal / CI)

```bash
# Static inspection + generate 7 Markdown reports + standalone report.html + JSON/CSV/SARIF/SVG badge
.venv/bin/forge inspect /path/to/repo --output-dir ./forge-out

# Static inspection + CI quality gate (exits code 2 on critical/high findings)
.venv/bin/forge inspect /path/to/repo --fail-on high --sarif-out forge.sarif

# Import offline OSV JSON vulnerability advisories into SQLite
.venv/bin/forge advisories import /path/to/osv-advisories.json
.venv/bin/forge advisories list

# Inspect AND execute discovered tests with explicit user confirmation
.venv/bin/forge inspect /path/to/repo --run-tests --confirm-test-execution

# Reproduce a previous run & output a GitHub PR Markdown comparison comment
.venv/bin/forge list
.venv/bin/forge reproduce <RUN_ID>
.venv/bin/forge compare <BASE_RUN_ID> <TARGET_RUN_ID> --markdown-summary

# Export standalone HTML, JSON, SARIF 2.1.0, SVG badge, or CSV (diagnostics | security | tests | inventory | operations)
.venv/bin/forge export <RUN_ID> --format html --out report.html
.venv/bin/forge export <RUN_ID> --format sarif --out forge.sarif
.venv/bin/forge export <RUN_ID> --format badge --out health-badge.svg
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
      - uses: flyguy21598-gif/project-forge@v2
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
    rev: v2.1.0
    hooks:
      - id: project-forge-inspect
```

---

## Core Modules

| Module | Capability | Source |
| --- | --- | --- |
| **A — Repository Intelligence** | Languages, frameworks, dependencies (`requirements.txt`, `pyproject.toml`, `package.json`, `go.mod`, `Cargo.toml`), configs, entry points, missing docs, suspicious/unused files, code duplication, SHA-256 fingerprint | [`repository.py`](backend/forge/analyzers/repository.py) |
| **B — Automated Code Diagnostics** | Python AST, TypeScript/JavaScript (`js_diagnostics.py`), Go (`go_diagnostics.py`), JSON/JSONC/TOML/YAML/INI syntax, broken imports, dependency conflicts, runtime hazards, complexity, dead code, error handling, coverage gaps, perf bottlenecks | [`diagnostics.py`](backend/forge/analyzers/diagnostics.py) |
| **C — Testing Laboratory** | Safe test discovery, explicit consent gate, isolated subprocess with timeout (`pytest`, `node --test`, Vitest, Jest, `go test`, `cargo test`), failure categorization, targeted failed-test re-runs, missing-test recommendations | [`lab.py`](backend/forge/testing/lab.py) |
| **D — Static Security Inspection** | Redacted credentials/keys, unsafe configs (incl. Python/Node/Go TLS verification bypasses), offline CVE advisories + OSV importer, SQL/eval/deserialization/XSS indicators, `shell=True`, weak auth/cookies, explicit non-pentest disclaimer | [`security.py`](backend/forge/analyzers/security.py) |
| **E — Engineering Time Savings** | Wall-clock telemetry per operation vs transparent, user-adjustable manual baseline minutes | [`time_savings.py`](backend/forge/metrics/time_savings.py) |
| **F — Documentation Generator** | Auto-generates `README.md`, `PROJECT_INVENTORY.md`, `ARCHITECTURE_REPORT.md`, `SECURITY_REPORT.md`, `TEST_REPORT.md`, `DEPENDENCY_REPORT.md`, `ENGINEERING_SUMMARY.md` with SHA-256 checksums | [`docs_generator.py`](backend/forge/reporting/docs_generator.py) |
| **G — Reproducibility & Exports** | Run IDs, tool/env snapshots, standalone offline HTML report (`html_report.py`), JSON, 5 CSV datasets, SARIF 2.1.0, SVG Health Badge, one-click reproduction, and run comparison with PR Markdown summary | [`exporter.py`](backend/forge/reporting/exporter.py) |
| **H — Web Dashboard** | React + TypeScript + Vite SPA backed by FastAPI and SQLite WAL persistence | [`frontend/`](frontend/) |

---

## Verification & Automated Tests

```bash
./run-tests.sh
```

Includes an independent [`validation_fixture/`](validation_fixture/) repository with deliberately planted syntax errors, broken imports, missing/vulnerable dependencies, broken JSON config, duplicated code, security indicators, passing tests, and failing tests, plus self-analysis against PROJECT FORGE's own codebase.

---

## Documentation

- [`docs/COMPARISON.md`](docs/COMPARISON.md) — Honest comparison vs SonarQube, Semgrep, Snyk, linters & Cloud AI reviewers
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Layered system design & SQLite schema
- [`docs/ACCEPTANCE_LEDGER.md`](docs/ACCEPTANCE_LEDGER.md) — Evidence-backed verification ledger
- [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — Honest technical scope & limitations
- [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md) — Step-by-step independent reproduction guide
- [`RELEASE_NOTES.md`](RELEASE_NOTES.md) — v2.1.0 / v2.0.0 / v1.0.0 release notes
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Open-source contributor guide
- [`marketing/OPEN_SOURCE_LAUNCH_KIT.md`](marketing/OPEN_SOURCE_LAUNCH_KIT.md) — Free community launch copy (Show HN, Reddit, Dev.to, Awesome Lists)
