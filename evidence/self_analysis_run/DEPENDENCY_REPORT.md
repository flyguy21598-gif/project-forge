# Dependency Report — project-forge

- **Run ID:** `forge-20261223T032111Z-0eed5bce`
- **Total Declared Dependencies:** 24

## Declared Dependencies

| Ecosystem | Package | Version Spec | Manifest | Scope |
| --- | --- | --- | --- | --- |
| npm | `@types/node` | `^26.6.12` | `frontend/package.json` | dev |
| npm | `@types/react` | `^19.3.4` | `frontend/package.json` | dev |
| npm | `@types/react-dom` | `^19.3.0` | `frontend/package.json` | dev |
| npm | `@vitejs/plugin-react` | `^6.3.1` | `frontend/package.json` | dev |
| npm | `oxlint` | `^1.98.0` | `frontend/package.json` | dev |
| npm | `react` | `^19.3.1` | `frontend/package.json` | prod |
| npm | `react-dom` | `^19.3.1` | `frontend/package.json` | prod |
| npm | `typescript` | `~7.1.2` | `frontend/package.json` | dev |
| npm | `vite` | `^8.4.5` | `frontend/package.json` | dev |
| python | `fastapi` | `==0.115.6` | `pyproject.toml` | prod |
| python | `fastapi` | `==0.115.6` | `requirements.txt` | prod |
| python | `flask` | `*` | `validation_fixture/requirements.txt` | prod |
| python | `httpx` | `==0.28.1` | `pyproject.toml` | dev |
| python | `httpx` | `==0.28.1` | `requirements-dev.txt` | dev |
| python | `pydantic` | `==2.10.5` | `pyproject.toml` | prod |
| python | `pydantic` | `==2.10.5` | `requirements.txt` | prod |
| python | `pytest` | `==8.3.4` | `pyproject.toml` | dev |
| python | `pytest` | `==8.3.4` | `requirements-dev.txt` | dev |
| python | `PyYAML` | `==6.0.2` | `pyproject.toml` | prod |
| python | `PyYAML` | `==6.0.2` | `requirements.txt` | prod |
| python | `PyYAML` | `==5.3.1` | `validation_fixture/requirements.txt` | prod |
| python | `requests` | `==2.28.0` | `validation_fixture/requirements.txt` | prod |
| python | `uvicorn` | `==0.34.0` | `pyproject.toml` | prod |
| python | `uvicorn` | `==0.34.0` | `requirements.txt` | prod |

## Dependency & Import Diagnostics (6)

- **[HIGH]** `validation_fixture/src/app.py:9` — Unresolved import `nonexistent_phantom_library_xyz` in validation_fixture/src/app.py: Module `nonexistent_phantom_library_xyz` is not part of Python stdlib, not found in the repository, not declared in dependency manifests, and not installed in the active Python environment.
- **[HIGH]** `validation_fixture/src/app.py:10` — Broken relative import `.does_not_exist_local` in validation_fixture/src/app.py: Relative import `.does_not_exist_local` does not resolve to any Python module or package in the repository.
- **[HIGH]** `validation_fixture/tests/test_broken_import.py:5` — Unresolved import `definitely_nonexistent_module_for_forge_validation` in validation_fixture/tests/test_broken_import.py: Module `definitely_nonexistent_module_for_forge_validation` is not part of Python stdlib, not found in the repository, not declared in dependency manifests, and not installed in the active Python environment.
- **[HIGH]** `validation_fixture/tests/test_calculator.py:5` — Unresolved import `src.calculator` in validation_fixture/tests/test_calculator.py: Module `src` is not part of Python stdlib, not found in the repository, not declared in dependency manifests, and not installed in the active Python environment.
- **[MEDIUM]** `pyproject.toml:1` — Conflicting version constraints for `pyyaml` (python): Dependency `pyyaml` is declared with inconsistent constraints across manifests: pyproject.toml (==6.0.2), requirements.txt (==6.0.2), validation_fixture/requirements.txt (==5.3.1).
- **[LOW]** `validation_fixture/requirements.txt:1` — Unpinned production dependency `flask` in validation_fixture/requirements.txt: `flask` in `validation_fixture/requirements.txt` has no version pin, which undermines reproducible builds.

## Known Vulnerability Advisory Matches (2)

- **[CRITICAL]** `validation_fixture/requirements.txt` — Known vulnerable dependency version: `PyYAML==5.3.1` (CVE-2020-14343): PyYAML < 5.4 allows arbitrary code execution via FullLoader/yaml.load on untrusted YAML. Installed/declared version `5.3.1` is below fixed version `5.4`.
- **[MEDIUM]** `validation_fixture/requirements.txt` — Known vulnerable dependency version: `requests==2.28.0` (CVE-2023-32681): Requests < 2.31.0 may leak Proxy-Authorization headers to destination servers on redirects. Installed/declared version `2.28.0` is below fixed version `2.31.0`.
