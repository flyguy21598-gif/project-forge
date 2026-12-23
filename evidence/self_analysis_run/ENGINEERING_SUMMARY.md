# Engineering Summary — project-forge

- **Run ID:** `forge-20261223T032111Z-0eed5bce`
- **Project Fingerprint:** `d8d6365b623ee7ad423ea99f3c7a96801cb3e9407f63321ebfa1e74a34dd67f9`
- **PROJECT FORGE Version:** `1.0.0` | **Python:** `3.12.16` | **Platform:** `Linux-6.18.65-x86_64-with-glibc2.39`

## Findings Overview

| Domain | Critical | High | Medium | Low | Info | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Code Diagnostics | 1 | 29 | 49 | 95 | 0 | **174** |
| Security Inspection | 4 | 5 | 9 | 0 | 0 | **18** |

**Testing Laboratory:** Not executed (discovered 31 test(s); explicit user confirmation required before execution).

## Engineering Time Savings (Measured vs Documented Manual Baseline)

- **Actual Automated Execution Time:** 3169.66 ms (0.0528 min)
- **Documented Manual Baseline:** 102.90 min
- **Estimated Net Time Saved:** **102.85 min**

> Estimated time saved = documented manual baseline minutes − actual measured automated execution time. Actual times are wall-clock durations recorded per operation; manual baselines are transparent, user-adjustable estimates representing manual engineering effort for equivalent inspection tasks.

| Operation | Actual (ms) | Files | Findings | Tests | Manual Baseline | Est. Saved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `repository_intelligence` | 304.71 ms | 106 | 43 | 0 | 20.60 min | 20.59 min |
| `code_diagnostics` | 857.81 ms | 106 | 174 | 0 | 33.20 min | 33.19 min |
| `security_inspection` | 399.98 ms | 106 | 18 | 0 | 25.90 min | 25.89 min |
| `testing_laboratory` | 120.05 ms | 11 | 0 | 0 | 3.20 min | 3.20 min |
| `documentation_generation` | 1.62 ms | 106 | 0 | 0 | 15.00 min | 15.00 min |
| `reproducibility_and_persistence` | 1485.49 ms | 106 | 0 | 0 | 5.00 min | 4.98 min |

## Prioritized Remediation Queue

1. [DIAG/CRITICAL] `validation_fixture/src/broken_syntax.py:6` — Python SyntaxError in validation_fixture/src/broken_syntax.py
1. [DIAG/HIGH] `backend/forge/analyzers/diagnostics.py:155` — High cyclomatic complexity (19) in `_strip_jsonc()`
1. [DIAG/HIGH] `backend/forge/analyzers/diagnostics.py:195` — High cyclomatic complexity (20) in `_check_config_files()`
1. [DIAG/HIGH] `backend/forge/analyzers/diagnostics.py:410` — High cyclomatic complexity (102) in `_check_python_ast_diagnostics()`
1. [DIAG/HIGH] `backend/forge/analyzers/diagnostics.py:983` — High cyclomatic complexity (39) in `_check_perf_and_io_patterns()`
1. [DIAG/HIGH] `backend/forge/analyzers/repository.py:263` — High cyclomatic complexity (21) in `_parse_pyproject_toml()`
1. [DIAG/HIGH] `backend/forge/analyzers/repository.py:412` — High cyclomatic complexity (27) in `_detect_frameworks()`
1. [DIAG/HIGH] `backend/forge/analyzers/repository.py:585` — High cyclomatic complexity (20) in `_detect_missing_documentation()`
1. [DIAG/HIGH] `backend/forge/analyzers/repository.py:663` — High cyclomatic complexity (28) in `_detect_suspicious_and_unused_files()`
1. [DIAG/HIGH] `backend/forge/analyzers/repository.py:763` — High cyclomatic complexity (34) in `_detect_duplicated_blocks()`
1. [SEC/CRITICAL] `validation_fixture/config/app_settings.py:5` — Potential exposed AWS Access Key ID in validation_fixture/config/app_settings.py
1. [SEC/CRITICAL] `validation_fixture/requirements.txt:1` — Known vulnerable dependency version: `PyYAML==5.3.1` (CVE-2020-14343)
1. [SEC/CRITICAL] `validation_fixture/src/app.py:16` — Potential SQL injection via string-interpolated query in validation_fixture/src/app.py
1. [SEC/CRITICAL] `validation_fixture/src/app.py:28` — Dynamic code execution via `eval()` in validation_fixture/src/app.py
1. [SEC/HIGH] `validation_fixture/config/app_settings.py:4` — Hardcoded credential indicator for `DB_PASSWORD` in validation_fixture/config/app_settings.py
1. [SEC/HIGH] `validation_fixture/src/app.py:22` — Subprocess invoked with `shell=True` via `subprocess.check_output`
1. [SEC/HIGH] `validation_fixture/src/app.py:33` — Unsafe `yaml.load()` without `SafeLoader` in validation_fixture/src/app.py
1. [SEC/HIGH] `validation_fixture/src/app.py:38` — Potential path traversal in dynamic `open()` call in validation_fixture/src/app.py
1. [SEC/HIGH] `validation_fixture/src/app.py:46` — Weak hash algorithm `hashlib.md5()` used in validation_fixture/src/app.py
