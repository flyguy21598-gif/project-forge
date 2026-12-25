# Release Notes — PROJECT FORGE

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
