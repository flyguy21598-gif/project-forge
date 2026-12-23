# PROJECT FORGE — Free Open-Source Launch & Community Kit

> **Distribution Principle:** 100% free, MIT-licensed, local-first, zero monetization, zero paywalls, zero paid API keys. All claims below are grounded directly in actual measured results from `evidence/`.

---

## 1. GitHub Repository Metadata (Organic Discovery)

- **Suggested Repo Name:** `project-forge`
- **Short Description (<= 160 chars):**
  `Free, local-first repo intelligence, Python AST diagnostics, static security checks, consent-gated test runner, and reproducible reports (FastAPI + React + SQLite).`
- **GitHub Topics / Tags:**
  `open-source`, `local-first`, `static-analysis`, `developer-tools`, `python`, `fastapi`, `react`, `typescript`, `sqlite`, `pytest`, `code-quality`, `security-scanner`, `reproducibility`
- **Screenshots ready to attach in README / Release / Posts:**
  - `evidence/screenshot_overview.png`
  - `evidence/screenshot_diagnostics.png`
  - `evidence/screenshot_testlab.png`
  - `evidence/screenshot_history_compare.png`

---

## 2. Hacker News — "Show HN" Post

**Title:**
`Show HN: Project Forge – Local-first code diagnostics, test lab, and reproducible reports (MIT)`

**Body (first comment after posting the GitHub URL):**
> Hi HN, I built Project Forge as a 100% free, MIT-licensed local engineering workbench that runs completely offline without paid APIs, AI subscriptions, or cloud services.
>
> **What it does locally (FastAPI + SQLite + React/TypeScript + CLI):**
> - **Repository intelligence:** language/framework breakdown, dependency manifests, entry points, missing docs, unreferenced files, sliding-window code duplication, and a deterministic SHA-256 project fingerprint.
> - **Evidence-based diagnostics:** Python AST + JSON/JSONC/TOML/YAML/INI checks (syntax errors, broken local/third-party imports, undeclared/conflicting deps, mutable defaults, dead code, complexity, perf patterns). Every finding includes file:line, severity, evidence status (`confirmed` vs `static_indicator`), reproduction steps, suggested fix, and verification method.
> - **Consent-gated test lab:** static test discovery first; never executes target repo code unless you explicitly confirm. Runs pytest in an isolated subprocess with timeouts, categorizes failures (`assertion_failure`, `import_error`, `type_or_value_error`, `timeout`), and lets you re-run only failed tests.
> - **Static security inspection:** redacted secrets/keys, unsafe configs, offline CVE version matching, SQL/eval/subprocess/path-traversal indicators — explicitly labeled as static indicators/config defects (not a pentest).
> - **Reproducibility & verification:** every run persists in SQLite with tool versions, config snapshot, 7 generated Markdown reports with SHA-256 checksums, JSON/CSV exports, and run-to-run diffs that verify which findings were actually resolved after you edit code.
>
> **Honest limitations:** Deep AST diagnostics are currently Python-focused (JS/TS/Go get inventory, config, duplication, XSS/text security, and test execution); offline CVE checks use a small curated local table rather than live NVD queries; subprocess test runs use timeouts rather than container sandboxing.
>
> One-command local startup: `./start.sh`. Feedback and PRs welcome!

---

## 3. Reddit Posts (Zero-Promotion, Community-First)

### r/Python
**Title:** `I built a free, local-first Python AST diagnostics, static security, and pytest verification workbench (FastAPI + SQLite + React, MIT)`

**Body:**
> I wanted a single local tool that runs offline (no cloud, no paid APIs) to inspect a repo, find real issues with concrete evidence, safely run pytest, generate Markdown/JSON/CSV reports, and verify whether fixes actually resolved findings across runs.
>
> **Highlights:**
> - Python AST checks for syntax errors, broken relative/third-party imports, undeclared/unpinned/conflicting dependencies, mutable defaults, unreachable code, cyclomatic complexity, bare `except:`, and loop bottlenecks
> - Static security checks with redacted secret evidence + offline CVE checks
> - Consent-gated `pytest` runner (isolated `--rootdir`, timeout enforcement, failure categorization, re-run failed tests only)
> - SQLite run history + run-to-run diff showing resolved vs persisting vs newly introduced findings
> - Includes an independent `validation_fixture/` repo with planted defects and a 25-test pytest suite (`./run-tests.sh`)
>
> Repo (MIT, completely free): `https://github.com/flyguy21598-gif/project-forge`
> Would appreciate feedback on the AST rules or ideas for additional checks.

### r/selfhosted & r/opensource
**Title:** `Project Forge (MIT): Self-hosted, 100% local software engineering analysis, test lab, and reporting dashboard`

**Body:**
> Sharing a free, MIT-licensed local-first tool I built for inspecting software repositories without sending source code to any cloud service or paid API.
>
> - Single-command startup (`./start.sh`) serving a React/TypeScript UI + FastAPI backend + local SQLite DB (`.forge_data/forge.db`)
> - Full CLI (`forge inspect`, `forge reproduce`, `forge compare`, `forge export`)
> - Generates 7 Markdown reports + JSON/CSV exports with SHA-256 checksums
> - Runs repository tests only after explicit user confirmation inside a timeout-enforced subprocess
> - Transparent, user-adjustable time-savings baseline comparing actual wall-clock run time (~2–3 seconds) against manual audit baselines
>
> Source & docs: `https://github.com/flyguy21598-gif/project-forge`

---

## 4. Dev.to / Hashnode Technical Article Outline

**Title:** `Building a Local-First Code Diagnostics & Reproducible Reporting Workbench with Python AST, FastAPI, and SQLite`

1. **The Problem:** Why developer audits scatter across 6 ad-hoc commands with no reproducible history or fix-verification diff.
2. **Design Constraints:** 100% offline, MIT-licensed, zero paid APIs, evidence-backed findings only, never execute untrusted repo code without consent.
3. **Architecture Walkthrough:** Module A–G backend pipeline + SQLite WAL persistence + React/TS dashboard.
4. **Real Bugs Found by Testing Against Itself:** How running Project Forge on its own codebase caught JSONC `tsconfig` false positives, pytest nested-`rootdir` leakage, and failure-categorization precedence bugs.
5. **Try It Locally:** `./start.sh` and `./run-tests.sh` + link to GitHub repo.

---

## 5. Short Social Posts (Bluesky / Mastodon / X / LinkedIn)

**Short version:**
> Released Project Forge v1.0 (MIT, 100% free & local-first): inspect local repos, run Python AST diagnostics + static security checks, safely execute & categorize pytest runs behind a consent gate, export 7 Markdown reports + JSON/CSV, and diff runs in SQLite to prove fixes worked.
>
> No cloud. No paid APIs. `./start.sh`
> `https://github.com/flyguy21598-gif/project-forge`

---

## 6. High-Leverage Free Open-Source Directories (Zero Cost)

Once pushed to a public GitHub repo, submit a clean PR / listing to:
1. **GitHub Topics** (automatic via repo tags above)
2. **Awesome Lists** (via GitHub PR):
   - `vinta/awesome-python` (Code Analysis / Testing tools)
   - `analysis-tools-dev/static-analysis`
   - `awesome-selfhosted/awesome-selfhosted` (Software Development / Dev Tools)
3. **AlternativeTo** & **OpenAlternative** (free open-source tool listings)
4. **PyPI** (`twine upload` if you want `pip install project-forge` discoverability)
