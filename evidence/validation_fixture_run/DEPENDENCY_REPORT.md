# Dependency Report — validation_fixture

- **Run ID:** `forge-20261223T032108Z-cc3ded02`
- **Total Declared Dependencies:** 3

## Declared Dependencies

| Ecosystem | Package | Version Spec | Manifest | Scope |
| --- | --- | --- | --- | --- |
| python | `flask` | `*` | `requirements.txt` | prod |
| python | `PyYAML` | `==5.3.1` | `requirements.txt` | prod |
| python | `requests` | `==2.28.0` | `requirements.txt` | prod |

## Dependency & Import Diagnostics (5)

- **[HIGH]** `src/app.py:9` — Unresolved import `nonexistent_phantom_library_xyz` in src/app.py: Module `nonexistent_phantom_library_xyz` is not part of Python stdlib, not found in the repository, not declared in dependency manifests, and not installed in the active Python environment.
- **[HIGH]** `src/app.py:10` — Broken relative import `.does_not_exist_local` in src/app.py: Relative import `.does_not_exist_local` does not resolve to any Python module or package in the repository.
- **[HIGH]** `tests/test_broken_import.py:5` — Unresolved import `definitely_nonexistent_module_for_forge_validation` in tests/test_broken_import.py: Module `definitely_nonexistent_module_for_forge_validation` is not part of Python stdlib, not found in the repository, not declared in dependency manifests, and not installed in the active Python environment.
- **[MEDIUM]** `src/app.py:8` — Undeclared third-party dependency `pydantic` imported in src/app.py: `pydantic` is imported in source code and happens to be present in the current environment, but is missing from `requirements.txt` and `pyproject.toml`.
- **[LOW]** `requirements.txt:1` — Unpinned production dependency `flask` in requirements.txt: `flask` in `requirements.txt` has no version pin, which undermines reproducible builds.

## Known Vulnerability Advisory Matches (2)

- **[CRITICAL]** `requirements.txt` — Known vulnerable dependency version: `PyYAML==5.3.1` (CVE-2020-14343): PyYAML < 5.4 allows arbitrary code execution via FullLoader/yaml.load on untrusted YAML. Installed/declared version `5.3.1` is below fixed version `5.4`.
- **[MEDIUM]** `requirements.txt` — Known vulnerable dependency version: `requests==2.28.0` (CVE-2023-32681): Requests < 2.31.0 may leak Proxy-Authorization headers to destination servers on redirects. Installed/declared version `2.28.0` is below fixed version `2.31.0`.
