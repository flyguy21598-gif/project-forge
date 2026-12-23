# Project Inventory — project-forge

- **Run ID:** `forge-20261223T032111Z-0eed5bce`
- **Repository Path:** `/home/antigravity/project-forge`
- **Project Fingerprint (SHA-256):** `d8d6365b623ee7ad423ea99f3c7a96801cb3e9407f63321ebfa1e74a34dd67f9`
- **Total Files:** 106 | **Source Files:** 60 | **Total Lines:** 15,721 | **Total Bytes:** 861,164

## Language Breakdown

| Language | Files | Lines | Bytes | Share |
| --- | ---: | ---: | ---: | ---: |
| Python | 43 | 7,948 | 317,125 | 50.56% |
| JSON | 9 | 3,512 | 166,092 | 22.34% |
| TypeScript | 13 | 2,642 | 91,306 | 16.81% |
| CSS | 1 | 815 | 15,357 | 5.18% |
| Markdown | 9 | 432 | 28,674 | 2.75% |
| Other | 16 | 154 | 237,002 | 0.98% |
| Text | 8 | 53 | 1,431 | 0.34% |
| Shell | 2 | 52 | 1,801 | 0.33% |
| Git | 2 | 37 | 409 | 0.24% |
| TOML | 1 | 34 | 738 | 0.22% |
| HTML | 1 | 22 | 864 | 0.14% |
| Makefile | 1 | 20 | 365 | 0.13% |

## Detected Frameworks & Tooling

| Framework | Category | Confidence | Evidence |
| --- | --- | --- | --- |
| FastAPI | Backend Web Framework | high | `pyproject.toml`, `requirements.txt` |
| Flask | Backend Web Framework | high | `validation_fixture/requirements.txt` |
| Pydantic | Data Validation | high | `pyproject.toml`, `requirements.txt` |
| Pytest | Testing Framework | high | `pyproject.toml`, `requirements-dev.txt` |
| React | Frontend UI Library | high | `frontend/package.json` |
| Vite | Frontend Build Tool | high | `frontend/package.json` |
| TypeScript | Typed JavaScript | high | `frontend/package.json` |

## Configuration Files (12)

- `Makefile`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/tsconfig.app.json`
- `frontend/tsconfig.json`
- `frontend/tsconfig.node.json`
- `frontend/vite.config.ts`
- `pyproject.toml`
- `requirements-dev.txt`
- `requirements.txt`
- `validation_fixture/config/broken_config.json`
- `validation_fixture/requirements.txt`

## Missing Documentation Indicators (2)

- **README.md** (`README.md`, importance: `high`): Repository has no root README documenting purpose, installation, and usage.
- **CHANGELOG.md / RELEASE_NOTES.md** (`CHANGELOG.md`, importance: `low`): No release history or changelog document found.

## Suspicious or Potentially Unused Files (8)

- `evidence/self_analysis_cli.log` (0 bytes): Empty file (0 bytes) — potentially leftover placeholder or unused artifact.
- `evidence/validation_fixture_cli.log` (497 bytes): Temporary, backup, or OS-generated artifact (`validation_fixture_cli.log`).
- `validation_fixture/scratch.bak` (0 bytes): Empty file (0 bytes) — potentially leftover placeholder or unused artifact.
- `validation_fixture/config/app_settings.py` (264 bytes): Python module `app_settings` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `validation_fixture/src/broken_syntax.py` (195 bytes): Python module `broken_syntax` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `validation_fixture/src/duplicated_a.py` (752 bytes): Python module `duplicated_a` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `validation_fixture/src/duplicated_b.py` (753 bytes): Python module `duplicated_b` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `validation_fixture/src/perf_and_dead.py` (876 bytes): Python module `perf_and_dead` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).

## Duplicated Code Blocks (33)

- Block `4d1e358e9ef7a8ac` (17 normalized lines): `backend/forge/testing/lab.py:L520-L537`, `backend/forge/testing/lab.py:L560-L577`
- Block `6388bc3ba3c2b3d3` (14 normalized lines): `validation_fixture/src/duplicated_a.py:L5-L21`, `validation_fixture/src/duplicated_b.py:L5-L21`
- Block `e531d4167d8b540c` (11 normalized lines): `backend/forge/reporting/exporter.py:L239-L249`, `backend/forge/storage/sqlite_store.py:L228-L238`
- Block `9d24d67bfd039884` (10 normalized lines): `backend/forge/analyzers/diagnostics.py:L529-L540`, `backend/forge/analyzers/diagnostics.py:L596-L608`
- Block `e3426dce4dccf755` (10 normalized lines): `frontend/src/components/DiagnosticsPanel.tsx:L113-L123`, `frontend/src/components/SecurityPanel.tsx:L107-L117`
- Block `2db44961d149f3e5` (9 normalized lines): `backend/forge/analyzers/repository.py:L275-L283`, `backend/forge/analyzers/repository.py:L293-L301`
- Block `4874f545639d321d` (9 normalized lines): `frontend/src/components/HistoryPanel.tsx:L279-L288`, `frontend/src/components/TestLabPanel.tsx:L323-L333`
- Block `e5bbd7eecf93809a` (8 normalized lines): `backend/forge/analyzers/security.py:L586-L593`, `backend/forge/analyzers/security.py:L616-L623`
- Block `9d199ef1f470828e` (8 normalized lines): `backend/forge/engine/orchestrator.py:L289-L296`, `backend/forge/engine/orchestrator.py:L366-L373`
- Block `3908e3b6de4b8044` (8 normalized lines): `backend/forge/testing/lab.py:L545-L552`, `backend/forge/testing/lab.py:L585-L592`
- Block `09df44ef72c0dde5` (8 normalized lines): `frontend/src/types.ts:L241-L248`, `frontend/src/types.ts:L263-L270`
- Block `00cc71085626fe85` (8 normalized lines): `frontend/src/components/DiagnosticsPanel.tsx:L61-L69`, `frontend/src/components/SecurityPanel.tsx:L56-L64`
- Block `92e214bec1f47554` (7 normalized lines): `backend/forge/testing/lab.py:L452-L459`, `backend/forge/testing/lab.py:L527-L534`, `backend/forge/testing/lab.py:L567-L574`
- Block `7030a6eb034f31d8` (7 normalized lines): `frontend/src/components/HistoryPanel.tsx:L280-L287`, `frontend/src/components/TestLabPanel.tsx:L325-L332`, `frontend/src/components/TimeSavingsPanel.tsx:L97-L103`
- Block `b880f3265ce5f444` (7 normalized lines): `backend/forge/analyzers/security.py:L493-L499`, `backend/forge/analyzers/security.py:L517-L523`
- Block `2b11d09133b54caa` (7 normalized lines): `backend/forge/analyzers/security.py:L660-L666`, `backend/forge/analyzers/security.py:L684-L690`
- Block `92d4b7623f44e456` (7 normalized lines): `backend/forge/engine/orchestrator.py:L161-L167`, `backend/forge/engine/orchestrator.py:L187-L193`
- Block `dee754e168d8104a` (7 normalized lines): `backend/forge/reporting/exporter.py:L111-L117`, `backend/forge/storage/sqlite_store.py:L178-L184`
- Block `397c736d270df469` (7 normalized lines): `backend/forge/storage/sqlite_store.py:L260-L266`, `backend/forge/storage/sqlite_store.py:L274-L280`
- Block `ae3bb401cac23da4` (6 normalized lines): `frontend/src/components/HistoryPanel.tsx:L281-L287`, `frontend/src/components/OverviewPanel.tsx:L117-L122`, `frontend/src/components/OverviewPanel.tsx:L168-L174`, `frontend/src/components/OverviewPanel.tsx:L205-L211`, `frontend/src/components/OverviewPanel.tsx:L233-L239`, `frontend/src/components/ReportsPanel.tsx:L172-L177`, `frontend/src/components/TestLabPanel.tsx:L326-L332`, `frontend/src/components/TimeSavingsPanel.tsx:L98-L103`
- Block `2626d84ec3c0b9bf` (6 normalized lines): `backend/forge/models.py:L137-L142`, `backend/forge/models.py:L216-L221`
- Block `cd303c820dc9fad1` (6 normalized lines): `backend/forge/analyzers/diagnostics.py:L550-L555`, `backend/forge/analyzers/diagnostics.py:L622-L627`
- Block `651b9046e8fecf33` (6 normalized lines): `backend/forge/analyzers/diagnostics.py:L886-L891`, `backend/forge/analyzers/diagnostics.py:L916-L921`
- Block `6cb833517bd4d125` (6 normalized lines): `backend/forge/analyzers/diagnostics.py:L1169-L1174`, `backend/forge/testing/lab.py:L73-L78`
- Block `a92b7eff56d38a2d` (6 normalized lines): `backend/forge/analyzers/repository.py:L91-L96`, `backend/forge/analyzers/repository.py:L110-L115`
- Block `b39d22b9b19e6cd7` (6 normalized lines): `backend/forge/reporting/docs_generator.py:L57-L62`, `backend/forge/reporting/docs_generator.py:L393-L398`
- Block `cc969537ee618bf6` (6 normalized lines): `backend/forge/reporting/exporter.py:L92-L98`, `backend/forge/reporting/exporter.py:L127-L133`
- Block `b4d4ab513ebf93a4` (6 normalized lines): `backend/forge/reporting/exporter.py:L148-L153`, `backend/forge/storage/sqlite_store.py:L202-L207`
- Block `c05ecd9a552225c3` (6 normalized lines): `backend/forge/storage/sqlite_store.py:L47-L52`, `backend/forge/storage/sqlite_store.py:L63-L68`
- Block `46036d5db1639a3d` (6 normalized lines): `frontend/src/types.ts:L118-L123`, `frontend/src/types.ts:L136-L141`
- Block `0b4fca5d3a6ffc8e` (6 normalized lines): `frontend/src/components/DiagnosticsPanel.tsx:L141-L149`, `frontend/src/components/SecurityPanel.tsx:L141-L149`
- Block `8c60e312ad746971` (6 normalized lines): `frontend/src/components/HistoryPanel.tsx:L65-L70`, `frontend/src/components/HistoryPanel.tsx:L80-L85`
- Block `f4c917b33991a196` (6 normalized lines): `frontend/src/components/HistoryPanel.tsx:L166-L171`, `frontend/src/components/HistoryPanel.tsx:L178-L183`

## Repository Structure

```text
.gitignore
LICENSE
Makefile
backend/forge/__init__.py
backend/forge/__main__.py
backend/forge/analyzers/__init__.py
backend/forge/analyzers/diagnostics.py
backend/forge/analyzers/repository.py
backend/forge/analyzers/security.py
backend/forge/api/__init__.py
backend/forge/api/app.py
backend/forge/cli.py
backend/forge/config.py
backend/forge/engine/__init__.py
backend/forge/engine/orchestrator.py
backend/forge/logging_config.py
backend/forge/metrics/__init__.py
backend/forge/metrics/time_savings.py
backend/forge/models.py
backend/forge/reporting/__init__.py
backend/forge/reporting/docs_generator.py
backend/forge/reporting/exporter.py
backend/forge/storage/__init__.py
backend/forge/storage/sqlite_store.py
backend/forge/testing/__init__.py
backend/forge/testing/lab.py
backend/project_forge.egg-info/PKG-INFO
backend/project_forge.egg-info/SOURCES.txt
backend/project_forge.egg-info/dependency_links.txt
backend/project_forge.egg-info/entry_points.txt
backend/project_forge.egg-info/requires.txt
backend/project_forge.egg-info/top_level.txt
evidence/live_verification.db
evidence/self_analysis_cli.log
evidence/validation_fixture_cli.log
evidence/validation_fixture_run/ARCHITECTURE_REPORT.md
evidence/validation_fixture_run/DEPENDENCY_REPORT.md
evidence/validation_fixture_run/ENGINEERING_SUMMARY.md
evidence/validation_fixture_run/PROJECT_INVENTORY.md
evidence/validation_fixture_run/README.md
evidence/validation_fixture_run/SECURITY_REPORT.md
evidence/validation_fixture_run/TEST_REPORT.md
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_diagnostics.csv
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_inventory.csv
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_operations.csv
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_security.csv
evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_tests.csv
forge.example.json
frontend/.gitignore
frontend/.oxlintrc.json
frontend/README.md
frontend/index.html
frontend/package-lock.json
frontend/package.json
frontend/public/favicon.svg
frontend/public/icons.svg
frontend/src/App.tsx
frontend/src/api.ts
frontend/src/assets/hero.png
frontend/src/assets/react.svg
frontend/src/assets/vite.svg
frontend/src/components/DiagnosticsPanel.tsx
frontend/src/components/HistoryPanel.tsx
frontend/src/components/OverviewPanel.tsx
frontend/src/components/RepoSelector.tsx
frontend/src/components/ReportsPanel.tsx
frontend/src/components/SecurityPanel.tsx
frontend/src/components/TestLabPanel.tsx
frontend/src/components/TimeSavingsPanel.tsx
frontend/src/main.tsx
frontend/src/styles/index.css
frontend/src/types.ts
frontend/tsconfig.app.json
frontend/tsconfig.json
frontend/tsconfig.node.json
frontend/vite.config.ts
pyproject.toml
requirements-dev.txt
requirements.txt
run-tests.sh
start.sh
tests/conftest.py
tests/test_api_and_cli.py
tests/test_diagnostics.py
tests/test_edge_cases_and_errors.py
tests/test_persistence_reproducibility_and_verification.py
tests/test_repository_intelligence.py
tests/test_security.py
tests/test_self_analysis.py
tests/test_testing_lab.py
tests/test_time_savings_and_reporting.py
validation_fixture/README.md
validation_fixture/config/app_settings.py
validation_fixture/config/broken_config.json
validation_fixture/requirements.txt
validation_fixture/scratch.bak
validation_fixture/src/__init__.py
validation_fixture/src/app.py
validation_fixture/src/broken_syntax.py
validation_fixture/src/calculator.py
validation_fixture/src/duplicated_a.py
validation_fixture/src/duplicated_b.py
validation_fixture/src/perf_and_dead.py
validation_fixture/tests/test_broken_import.py
validation_fixture/tests/test_calculator.py
```
