# How PROJECT FORGE Compares to the Competition

Developers have plenty of great point tools—linters, SAST scanners, SCA platforms, and cloud AI reviewers. **PROJECT FORGE v2.1** does not try to replace every specialized compiler or enterprise security suite. Instead, it solves a specific gap: **a single, 100% free, zero-cloud, MIT-licensed local engineering workbench** that takes an unfamiliar or evolving repository and produces **evidence-backed diagnostics, redacted static security checks, safe test execution, reproducible run-to-run fix verification, and shareable offline reports** in ~2–3 seconds.

---

## Side-by-Side Comparison

| Capability | PROJECT FORGE v2.1 (MIT) | SonarQube / SonarCloud | Semgrep (OSS / Pro) | Snyk (Free / Paid) | Ruff / Bandit / ESLint | Cloud AI Code Reviewers |
| --- | --- | --- | --- | --- | --- | --- |
| **100% Local-First & Air-Gapped** | **Yes** — zero network calls, zero accounts, zero telemetry | Self-host requires Java + Postgres + server; Cloud sends code | OSS CLI is local; App/Pro & cross-file taint require cloud/login | Requires Snyk account & cloud API sync | **Yes** (CLI-only, per language) | **No** — uploads source code to third-party LLM APIs |
| **Price & License** | **Free forever (MIT)** — no seat caps, no paywalled rules | Community is limited; branch/PR/security taint are paid | OSS rules free; Pro taint/secrets/supply-chain paid | Free tier has monthly test caps; teams pay per dev | Free (MIT/Apache), but requires stitching 4–6 tools | Paid per seat / token usage |
| **Setup Time** | **~30 seconds** (`docker run`, `pip install`, or `./start.sh`) | Heavy server stack or SaaS onboarding | Fast CLI, separate setup for UI/dashboards | CLI + account auth + org setup | Fast per tool, manual config per repo | GitHub App + billing setup |
| **All-in-One Workbench** (Inventory + Diagnostics + Security + Tests + 7 Docs + Dashboard) | **Yes** — unified CLI, REST API, SQLite history, React UI | Code quality + security dashboard (no test runner or doc generator) | SAST + secrets + SCA (no test runner, repo inventory, or doc generator) | Security/SCA focus (no code diagnostics, test runner, or docs) | Single-purpose CLI linters; no dashboard or run history | PR comments only; no deterministic inventory or test lab |
| **Consent-Gated Testing Lab** | **Yes** — static discovery first; runs `pytest`, `node --test`, Vitest, Jest, `go test`, `cargo test` only after explicit consent, with timeout & failed-only re-run | Consumes external coverage/test reports; does not run tests safely | No test execution | No test execution | No test execution | No local test lab |
| **6-Field Evidence Discipline** (`location`, `severity`, `explanation`, `reproduction`, `suggested_fix`, `verification_method`) + `confirmed` vs `static_indicator` | **Mandatory on every finding** | Rules + docs, less explicit distinction between confirmed vs heuristic | Rule message + snippet | Advisory / SAST message | Short linter code & line | Free-form prose; prone to hallucinations |
| **Run-to-Run Fix Verification** | **Built-in SQLite diffing** (`Reproduce`, `Compare Runs`, GitHub PR Markdown summary, SHA-256 fingerprint, env diff) | Issue tracking on server | Findings tracking in Cloud App | Project snapshots in Cloud | Stateless (no built-in history) | Stateless per PR; non-deterministic |
| **Offline Deliverables** | **7 Markdown docs + standalone offline HTML report + SARIF 2.1.0 + JSON + 5 CSVs + SVG Health Badge** | Web UI / paid PDF reports | SARIF / JSON / CLI | Web UI / SARIF / JSON | Terminal / JSON / SARIF | PR comments only |
| **Zero-Hallucination Determinism** | **100% deterministic** AST, regex, manifest, and real subprocess output | **Deterministic** | **Deterministic** | **Deterministic** | **Deterministic** | Non-deterministic LLM outputs |

---

## 5 Things PROJECT FORGE Does Differently

1. **Zero Cloud, Zero Accounts, Zero Subscriptions — Forever (MIT).**
   - Enterprise security/quality platforms either upload proprietary code to SaaS servers, cap private repositories behind paywalls, or require maintaining heavy server infrastructure (JVM + database). PROJECT FORGE runs locally on a laptop, air-gapped CI runner, or single Docker container with embedded SQLite.
2. **6-in-1 Integrated Workflow Instead of Gluing 6 Separate Tools.**
   - Normally, auditing an inherited repository requires running `cloc`/`scc`, `ruff`/`eslint`/`go vet`, `bandit`/`gitleaks`, `pip-audit`/`npm audit`, `pytest`/`vitest`, and manually writing onboarding docs. PROJECT FORGE performs repository intelligence, multi-language diagnostics (Python, JS/TS, Go), redacted security + offline OSV CVE scanning, consent-gated test execution (Python, JS/TS, Go, Rust), deterministic 0–100 health scoring, and 7 Markdown reports + a standalone offline HTML report in one pass.
3. **Consent-Gated Testing Lab for Untrusted Code.**
   - Running tests on an unfamiliar repository can execute arbitrary code. PROJECT FORGE always discovers tests statically first, warns the user, and executes suites (`pytest`, `node --test`, Vitest, Jest, `go test`, `cargo test`) only after explicit opt-in (`--confirm-test-execution` or UI checkbox) inside an isolated `shell=False` subprocess with timeouts, failure categorization, and targeted failed-test re-runs.
4. **Honest Evidence Discipline (Zero AI Hallucinations, Zero Inflated Claims).**
   - Every diagnostic and security finding carries 6 structured fields and explicitly distinguishes **`confirmed`** defects (syntax errors, broken imports, failing tests) from **`static_indicator`** heuristics and **`advisory_match`** version checks—plus an explicit non-pentest disclaimer.
5. **Built-In Reproducibility & Proof of Resolution.**
   - Every run stores a SHA-256 repository fingerprint, tool/environment snapshot, configuration snapshot, and report checksums in SQLite. After fixing bugs, developers re-run and compare before/after to generate a verifiable GitHub PR Markdown summary proving which findings were resolved, which persist, and whether any new regressions were introduced.

---

## Where Specialized Competitors Are Stronger (Honest Trade-Offs)

PROJECT FORGE values engineering honesty over marketing hype. You should **pair** PROJECT FORGE with specialized tools when you need:

- **Deep cross-file taint tracking & dataflow analysis:** Semgrep Pro, CodeQL, and SonarQube Enterprise trace complex inter-procedural taint paths across large enterprise frameworks; PROJECT FORGE performs fast single-file AST and pattern inspection.
- **Live continuous SaaS vulnerability feeds & auto-fix PRs:** Snyk, Dependabot, and Renovate sync continuously with cloud CVE databases. PROJECT FORGE stays 100% offline by design (shipping 29+ curated multi-ecosystem advisories plus an offline OSV JSON importer via `forge advisories import`).
- **Compiler-grade type checking & auto-formatting:** Use `mypy`/`pyright`, `tsc`, `go vet`/`staticcheck`, `cargo clippy`, and `ruff --fix` for full type inference and automatic code reformatting.
- **Enterprise multi-team RBAC & governance:** SonarQube Enterprise and Snyk Enterprise provide org-wide SSO, compliance dashboards, and policy administration across hundreds of repositories.

## Ideal Fit

PROJECT FORGE shines when you want **instant, deterministic, zero-cost, privacy-preserving engineering intelligence** on local repositories, air-gapped environments, open-source projects, inherited codebases, or GitHub Actions CI pipelines (with native SARIF 2.1.0 Code Scanning and standalone offline HTML reports).
