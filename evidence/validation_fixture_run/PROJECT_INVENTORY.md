# Project Inventory — validation_fixture

- **Run ID:** `forge-20261223T032108Z-cc3ded02`
- **Repository Path:** `/home/antigravity/project-forge/validation_fixture`
- **Project Fingerprint (SHA-256):** `1eeb8a9e844721764748fa8001bf23f14740da65aca6bd0edc32cec42c391715`
- **Total Files:** 14 | **Source Files:** 10 | **Total Lines:** 218 | **Total Bytes:** 6,350

## Language Breakdown

| Language | Files | Lines | Bytes | Share |
| --- | ---: | ---: | ---: | ---: |
| Python | 10 | 207 | 6,086 | 94.95% |
| JSON | 1 | 5 | 85 | 2.29% |
| Text | 1 | 4 | 138 | 1.83% |
| Markdown | 1 | 2 | 41 | 0.92% |
| Other | 1 | 0 | 0 | 0.00% |

## Detected Frameworks & Tooling

| Framework | Category | Confidence | Evidence |
| --- | --- | --- | --- |
| Flask | Backend Web Framework | high | `requirements.txt` |
| Pytest | Testing Framework | medium | `tests/test_calculator.py` |

## Configuration Files (2)

- `config/broken_config.json`
- `requirements.txt`

## Missing Documentation Indicators (5)

- **README.md (incomplete)** (`README.md`, importance: `medium`): README.md is very short (40 chars) and likely lacks setup/usage instructions.
- **LICENSE** (`LICENSE`, importance: `medium`): No license file detected at repository root; usage rights are ambiguous.
- **.gitignore** (`.gitignore`, importance: `low`): No .gitignore file found at repository root to prevent committing build/env artifacts.
- **CHANGELOG.md / RELEASE_NOTES.md** (`CHANGELOG.md`, importance: `low`): No release history or changelog document found.
- **Architecture Documentation** (`docs/ARCHITECTURE.md`, importance: `medium`): Repository contains 8 non-test source files but no dedicated docs/ or architecture guide.

## Suspicious or Potentially Unused Files (7)

- `scratch.bak` (0 bytes): Empty file (0 bytes) — potentially leftover placeholder or unused artifact.
- `config/app_settings.py` (264 bytes): Python module `app_settings` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `src/app.py` (1736 bytes): Python module `app` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `src/broken_syntax.py` (195 bytes): Python module `broken_syntax` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `src/duplicated_a.py` (752 bytes): Python module `duplicated_a` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `src/duplicated_b.py` (753 bytes): Python module `duplicated_b` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).
- `src/perf_and_dead.py` (876 bytes): Python module `perf_and_dead` is not referenced by any `import` statement and is not a detected entry point or test module (potential orphan/unused file).

## Duplicated Code Blocks (1)

- Block `6388bc3ba3c2b3d3` (14 normalized lines): `src/duplicated_a.py:L5-L21`, `src/duplicated_b.py:L5-L21`

## Repository Structure

```text
README.md
config/app_settings.py
config/broken_config.json
requirements.txt
scratch.bak
src/__init__.py
src/app.py
src/broken_syntax.py
src/calculator.py
src/duplicated_a.py
src/duplicated_b.py
src/perf_and_dead.py
tests/test_broken_import.py
tests/test_calculator.py
```
