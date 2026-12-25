# Release Notes — PROJECT FORGE

## v2.1.0 (2026-12-25)

Multi-language expansion (Go & Rust), standalone zero-dependency offline HTML reports, and transparent competitive positioning resolving issues #15, #16, and #17:

### New Capabilities

- **Standalone Offline HTML Engineering Report Export (Closes #15):**
  - Added [`backend/forge/reporting/html_report.py`](backend/forge/reporting/html_report.py) rendering a single zero-dependency, self-contained HTML report with embedded Health Score SVG badge, interactive client-side severity filtering (`all`, `critical`, `high`, `medium`, `low`), 6-field diagnostic & security cards, explicit non-pentest disclaimer, test laboratory results, time-savings breakdown, and SHA-256 reproducibility footer.
  - Exposed via `GET /api/runs/{run_id}/export/html`, CLI `forge export <run_id> --format html --out report.html`, automatic `report.html` output in `--output-dir` (now published live on GitHub Pages), and an **"Export Offline HTML Report"** button in the web dashboard.
- **Go Static Diagnostics & TLS Security Inspection (Closes #16):**
  - Added [`backend/forge/analyzers/go_diagnostics.py`](backend/forge/analyzers/go_diagnostics.py) detecting empty `if err != nil {}` error-swallowing blocks (`DIAG-GO-ERR-002`), discarded error returns via `_` on critical stdlib/DB calls (`DIAG-GO-ERR-001`), library `panic()` calls in non-main packages (`DIAG-GO-RUNTIME-001`), `http.ListenAndServe` without timeouts (`DIAG-GO-PERF-001`), and unused Go imports (`DIAG-GO-DEAD-001`).
  - Extended [`backend/forge/analyzers/security.py`](backend/forge/analyzers/security.py) (`SEC-CFG-002`) to detect Go TLS verification bypasses (`InsecureSkipVerify: true`).
- **Rust `Cargo.toml` Dependency Parser & `cargo test` Lab Support (Closes #17):**
  - Added stdlib `tomllib` `Cargo.toml` parser in [`backend/forge/analyzers/repository.py`](backend/forge/analyzers/repository.py) covering `[dependencies]`, `[dev-dependencies]`, and `[build-dependencies]` — automatically feeding Rust crates into built-in and OSV offline CVE matching (e.g., `openssl < 0.10.64` → `CVE-2024-0727`).
  - Added Rust `#[test]` / `#[tokio::test]` discovery, `parse_cargo_test_output()` (stable line format + JSON events), and consent-gated `cargo test` execution in [`backend/forge/testing/lab.py`](backend/forge/testing/lab.py).
- **Honest Competitive Positioning:**
  - Added [`docs/COMPARISON.md`](docs/COMPARISON.md) detailing side-by-side differences and honest trade-offs versus SonarQube/SonarCloud, Semgrep, Snyk, CLI linters (Ruff/Bandit/ESLint), and Cloud AI code reviewers.
- **Security False-Positive Hardening:**
  - Guarded code/config security rules (`SEC-CRED-001`, `SEC-CFG-001/002/003`) against firing on prose documentation files (`.md`, `.rst`, `.txt`) while keeping exposed API key scanning active everywhere.

### Verification

- **33 / 33 automated pytest tests passing** (`./run-tests.sh` including React/TypeScript Vite production build + `tests/test_v21_capabilities.py`), and self-analysis (`forge inspect . --config forge.self.json --fail-on critical`) passes with **0 security findings**.

---

## v2.0.0 (2026-12-25)

Major multi-language, security intelligence, CI verification, and developer-experience release resolving issues #1, #2, #3, and #4:

### New Capabilities

- **Offline OSV Vulnerability Importer & Expanded Multi-Ecosystem CVE Database (Closes #1):**
  - Expanded built-in offline CVE coverage to **29+ curated advisories** across **Python, npm, Go, and Rust**.
  - Added standard [OSV JSON](https://ossf.github.io/osv-schema/) offline importer persisted in SQLite (`forge advisories import <file-or-dir>`, `forge advisories list`, `forge advisories clear`, and `POST/GET/DELETE /api/advisories`).
- **TypeScript & JavaScript Static Diagnostics Engine (Closes #2):**
  - Added [`backend/forge/analyzers/js_diagnostics.py`](backend/forge/analyzers/js_diagnostics.py) detecting broken relative ES/CommonJS imports, undeclared npm dependencies missing from `package.json`, empty `catch {}` blocks, leftover `debugger` statements, and unused named ES imports across `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, `.cjs`.
- **Structured Multi-Language Test Lab Parsers (Closes #3):**
  - Added live `node --test` TAP execution & structured per-test parser, Vitest (`--reporter=json`) & Jest (`--json`) parsers, and Go (`go test -json`) structured test-event parsing with failure categorization and targeted failed-test re-runs.
- **GitHub Pull Request Markdown Verification Summary (Closes #4):**
  - Added `forge compare <base> <target> --markdown-summary`, `GET /api/compare/markdown`, and an interactive **"Show / Copy GitHub PR Markdown Summary"** panel inside the web dashboard's History & Compare tab.
- **Deterministic Engineering Health Score & SVG Shield Badge:**
  - Transparent 0–100 score and `A+`–`F` grade with capped, itemized deductions, downloadable SVG shield badge (`GET /api/runs/{run_id}/badge.svg`, `forge export --format badge`), and live dashboard rendering.
- **Zero-Friction Distribution:**
  - `.pre-commit-hooks.yaml`, reusable `action.yml` with SARIF 2.1.0, GHCR container images (`ghcr.io/flyguy21598-gif/project-forge`), direct wheel/sdist GitHub Release downloads, and live self-updating GitHub Pages showcase with CI-generated sample reports.

### Verification

- **30 / 30 automated pytest tests passing** (`./run-tests.sh`), including live Python `pytest` and live Node.js `node --test` execution, OSV import/match end-to-end, JS/TS planted defect validation, SARIF 2.1.0, SVG badge, PR Markdown summary, and self-analysis.

---

## v1.0.0 (2026-12-23)

Initial release delivering Modules A–I (Repository Intelligence, Python AST Diagnostics, Consent-Gated Testing Laboratory, Static Security Inspection, Engineering Time Savings, 7 Auto-Generated Markdown Reports, Reproducibility & JSON/CSV Exports, React/TypeScript Dashboard, and CLI).
