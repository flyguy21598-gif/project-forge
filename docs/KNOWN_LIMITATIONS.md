# Known Limitations — PROJECT FORGE v1.0.0

PROJECT FORGE prioritizes honest, evidence-backed engineering results over inflated claims. The following limitations are explicitly documented:

1. **Language Depth Asymmetry:**
   - **Python** is supported end-to-end with full AST syntax parsing, relative & third-party import resolution, dependency manifest cross-checking, cyclomatic complexity, dead-code analysis, performance pattern detection, AST security analysis, and native `pytest` JUnit XML test execution & targeted failed-test re-runs.
   - **TypeScript/JavaScript, Go, JSON, JSONC, YAML, TOML, and INI** are supported for repository inventory, framework/dependency detection, config validation, code duplication, text/XSS security scanning, and test discovery/execution (`npm test`, `go test`), but do not yet have full language-specific AST symbol resolution or dead-code analysis comparable to Python.

2. **Static Security Scope (Not a Penetration Test):**
   - Security inspection performs static pattern analysis, AST call-site checks, configuration audits, and local CVE version comparisons.
   - It cannot prove runtime exploitability, trace cross-file taint flows through arbitrary dynamic frameworks, or guarantee the absence of vulnerabilities. Every finding is explicitly labeled `static_indicator`, `verified_configuration_defect`, or `advisory_match`.

3. **Offline Vulnerability Advisory Database:**
   - Because PROJECT FORGE is strictly local-first and requires no external API keys or cloud connectivity, dependency CVE matching uses an embedded curated database of 13 high-impact Python and npm advisories (`backend/forge/analyzers/security.py`). It does not automatically sync live NVD/OSV feeds while offline.

4. **Subprocess Test Execution Isolation:**
   - Tests run in a controlled local subprocess (`shell=False`) with isolated pytest rootdir/config and strict timeout enforcement, gated behind an explicit user confirmation checkbox/flag.
   - It does not spin up a Docker container or Linux namespace sandbox; therefore, users must still review untrusted repositories before granting test execution permission.

5. **Heuristic Static Indicators:**
   - Unreferenced top-level functions (`DIAG-DEAD-003`) and missing test coverage (`DIAG-TESTCOV-001`) are static heuristics and cannot detect dynamically invoked plugins, reflection, or external library callers. They are explicitly marked `evidence_status="static_indicator"`.

6. **Manual Time-Savings Baselines:**
   - Actual automated execution times are measured directly via `time.perf_counter()`, whereas manual engineering comparison baselines are transparent estimates documented in `config.py` and adjustable by the user. Actual savings vary by developer experience and repository complexity.
