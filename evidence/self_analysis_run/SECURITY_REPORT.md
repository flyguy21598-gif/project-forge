# Security Inspection Report — project-forge

> **IMPORTANT DISCLAIMER:** PROJECT FORGE performs static security inspection and local dependency advisory matching. It is NOT a complete penetration test and cannot guarantee the absence of vulnerabilities. All findings are labeled as static indicators, configuration defects, or advisory matches and require engineering verification.

- **Run ID:** `forge-20261223T032111Z-0eed5bce`
- **Project Fingerprint:** `d8d6365b623ee7ad423ea99f3c7a96801cb3e9407f63321ebfa1e74a34dd67f9`
- **Total Findings:** 18 (Critical: 4, High: 5, Medium: 9, Low: 0, Info: 0)
- **By Classification:** Static Indicators: 10 | Verified Config Defects: 6 | Advisory Matches: 2

## Detailed Findings

### [CRITICAL] Potential exposed AWS Access Key ID in validation_fixture/config/app_settings.py

- **Finding ID:** `sec-87460f42a8e0` | **Rule:** `SEC-KEY-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/config/app_settings.py:5` | **CWE:** `CWE-798` | **OWASP:** A02:2021 Cryptographic Failures
- **Explanation:** Line 5 matches the token format of a AWS Access Key ID. Hardcoded keys in source control can be compromised if the repository is shared.
- **Evidence:** `L5: matched AWS Access Key ID (AKIA***REDACTED***LE)`
- **Reproduction:** Inspect validation_fixture/config/app_settings.py:L5.
- **Suggested Fix:** Revoke/rotate the key if live, remove it from source code, and load secrets via environment variables or a secret manager.
- **Verification Method:** Confirm literal secret is removed and re-run PROJECT FORGE security scan.

### [CRITICAL] Known vulnerable dependency version: `PyYAML==5.3.1` (CVE-2020-14343)

- **Finding ID:** `sec-e9ee00483554` | **Rule:** `SEC-DEP-001` | **Classification:** `advisory_match`
- **Location:** `validation_fixture/requirements.txt:1` | **CWE:** `CWE-1395` | **OWASP:** A06:2021 Vulnerable and Outdated Components
- **Explanation:** PyYAML < 5.4 allows arbitrary code execution via FullLoader/yaml.load on untrusted YAML. Installed/declared version `5.3.1` is below fixed version `5.4`.
- **Evidence:** `validation_fixture/requirements.txt: PyYAML ==5.3.1 (Advisory: CVE-2020-14343)`
- **Reproduction:** Inspect `validation_fixture/requirements.txt` for `PyYAML` and compare against CVE-2020-14343.
- **Suggested Fix:** Upgrade `PyYAML` to version `>=5.4` in `validation_fixture/requirements.txt` and re-run tests.
- **Verification Method:** Verify `PyYAML` version is `>=5.4` and re-run security inspection.

### [CRITICAL] Potential SQL injection via string-interpolated query in validation_fixture/src/app.py

- **Finding ID:** `sec-80a869207da6` | **Rule:** `SEC-INJ-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:16` | **CWE:** `CWE-89` | **OWASP:** A03:2021 Injection
- **Explanation:** Database `.execute()` is called with a dynamically formatted SQL string (f-string, `%`, `.format`, or `+`). Unsanitized parameters can alter query structure.
- **Evidence:** `L16: cursor.execute(f"SELECT id, username FROM users WHERE username = '{username}'")`
- **Reproduction:** Inspect SQL construction at validation_fixture/src/app.py:L16 and test with input containing `' OR '1'='1`.
- **Suggested Fix:** Use parameterized queries (`cursor.execute('SELECT ... WHERE id = ?', (user_id,))`).
- **Verification Method:** Verify parameterized placeholders are used and add a SQL injection regression test.

### [CRITICAL] Dynamic code execution via `eval()` in validation_fixture/src/app.py

- **Finding ID:** `sec-f4ecae35d8db` | **Rule:** `SEC-INJ-002` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:28` | **CWE:** `CWE-95` | **OWASP:** A03:2021 Injection
- **Explanation:** Calling `eval()` executes arbitrary Python code and leads to remote code execution if reachable by untrusted input.
- **Evidence:** `L28: return eval(expr)`
- **Reproduction:** Trace input reaching `eval()` at validation_fixture/src/app.py:L28.
- **Suggested Fix:** Replace `eval()` with `ast.literal_eval()` for data literals or use an explicit safe parser/dispatch table.
- **Verification Method:** Confirm dynamic `eval`/`exec` is eliminated and run unit tests.

### [HIGH] Hardcoded credential indicator for `DB_PASSWORD` in validation_fixture/config/app_settings.py

- **Finding ID:** `sec-6ba590482d23` | **Rule:** `SEC-CRED-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/config/app_settings.py:4` | **CWE:** `CWE-798` | **OWASP:** A07:2021 Identification and Authentication Failures
- **Explanation:** Variable `DB_PASSWORD` is assigned a literal string value in source/configuration code. Verify whether this is a real credential or test fixture.
- **Evidence:** `L4: DB_PASSWORD = "fixt***REDACTED***9!"`
- **Reproduction:** Inspect validation_fixture/config/app_settings.py:L4.
- **Suggested Fix:** Load `DB_PASSWORD` from environment variables (`os.environ.get(...)`) or a local untracked `.env` file.
- **Verification Method:** Confirm credential is externalized and verify app starts with env var configuration.

### [HIGH] Subprocess invoked with `shell=True` via `subprocess.check_output`

- **Finding ID:** `sec-1667821b2ba8` | **Rule:** `SEC-SUBPROC-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:22` | **CWE:** `CWE-78` | **OWASP:** A03:2021 Injection
- **Explanation:** `subprocess.check_output(..., shell=True)` invokes a system shell, creating OS command injection risk if any command argument incorporates external or untrusted data.
- **Evidence:** `L22: out = subprocess.check_output(f"echo {user_cmd}", shell=True, text=True)`
- **Reproduction:** Inspect `subprocess.check_output` arguments at validation_fixture/src/app.py:L22.
- **Suggested Fix:** Pass the command as an argument list (`['cmd', arg1]`) with `shell=False`.
- **Verification Method:** Confirm `shell=True` is removed and test command execution with special characters.

### [HIGH] Unsafe `yaml.load()` without `SafeLoader` in validation_fixture/src/app.py

- **Finding ID:** `sec-74225eeda53a` | **Rule:** `SEC-INJ-003` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:33` | **CWE:** `CWE-502` | **OWASP:** A08:2021 Software and Data Integrity Failures
- **Explanation:** Calling `yaml.load()` without `SafeLoader` permits arbitrary Python object instantiation.
- **Evidence:** `L33: return yaml.load(raw_yaml)`
- **Reproduction:** Inspect `yaml.load()` call at validation_fixture/src/app.py:L33.
- **Suggested Fix:** Replace `yaml.load(...)` with `yaml.safe_load(...)`.
- **Verification Method:** Verify `yaml.safe_load()` is used and test YAML loading.

### [HIGH] Potential path traversal in dynamic `open()` call in validation_fixture/src/app.py

- **Finding ID:** `sec-653eb59cb4ef` | **Rule:** `SEC-FILE-003` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:38` | **CWE:** `CWE-22` | **OWASP:** A01:2021 Broken Access Control
- **Explanation:** File path passed to `open()` combines a base path with a variable that may originate from external input without visible `.resolve()` / `is_relative_to()` containment enforcement.
- **Evidence:** `L38: f = open(os.path.join("/var/data/uploads", user_filename), "r", encoding="utf-8")`
- **Reproduction:** Test `validation_fixture/src/app.py` at line 38 with a filename containing `../../etc/passwd`.
- **Suggested Fix:** Resolve the final path with `Path(base, name).resolve()` and enforce `resolved.is_relative_to(base.resolve())`.
- **Verification Method:** Add a unit test confirming `../` paths are rejected with a 400/ValueError.

### [HIGH] Weak hash algorithm `hashlib.md5()` used in validation_fixture/src/app.py

- **Finding ID:** `sec-d04189623b04` | **Rule:** `SEC-AUTH-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/src/app.py:46` | **CWE:** `CWE-328` | **OWASP:** A02:2021 Cryptographic Failures
- **Explanation:** `hashlib.md5()` is cryptographically broken and unsuitable for password hashing or security digests.
- **Evidence:** `L46: return hashlib.md5(password.encode("utf-8")).hexdigest()`
- **Reproduction:** Inspect hash usage at validation_fixture/src/app.py:L46.
- **Suggested Fix:** Use `argon2`, `bcrypt`, or `hashlib.scrypt` / `pbkdf2_hmac` for passwords, or `hashlib.sha256` for integrity digests.
- **Verification Method:** Confirm strong password hashing / SHA-256 is in place and auth tests pass.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in evidence/validation_fixture_run/SECURITY_REPORT.md

- **Finding ID:** `sec-e046542cf437` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `evidence/validation_fixture_run/SECURITY_REPORT.md:107` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L107: - **Evidence:** `L3: DEBUG = True``
- **Reproduction:** Inspect evidence/validation_fixture_run/SECURITY_REPORT.md:L107.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Permissive wildcard CORS policy (`*`) in evidence/validation_fixture_run/SECURITY_REPORT.md

- **Finding ID:** `sec-1ecf69030ac2` | **Rule:** `SEC-WEB-001` | **Classification:** `static_indicator`
- **Location:** `evidence/validation_fixture_run/SECURITY_REPORT.md:117` | **CWE:** `CWE-942` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Allowing all origins (`*`) can permit unintended cross-origin access if sensitive endpoints or credentials are exposed.
- **Evidence:** `L117: - **Evidence:** `L7: "allow_origins": ["*"],``
- **Reproduction:** Inspect CORS middleware configuration at evidence/validation_fixture_run/SECURITY_REPORT.md:L117.
- **Suggested Fix:** Restrict `allow_origins` to explicitly trusted origin URLs.
- **Verification Method:** Send a cross-origin request with an untrusted `Origin` header and confirm it is rejected.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json

- **Finding ID:** `sec-47a985492905` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:1199` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L1199: "title": "Debug mode enabled unconditionally (`DEBUG = True`) in config/app_settings.py",`
- **Reproduction:** Inspect evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:L1199.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json

- **Finding ID:** `sec-76bff2f2ed20` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:1201` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L1201: "evidence": "L3: DEBUG = True",`
- **Reproduction:** Inspect evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:L1201.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json

- **Finding ID:** `sec-ccc7b43bc049` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:1537` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L1537: "content": "# Security Inspection Report \u2014 validation_fixture\n\n> **IMPORTANT DISCLAIMER:** PROJECT FORGE performs static security ins`
- **Reproduction:** Inspect evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02.json:L1537.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_security.csv

- **Finding ID:** `sec-009f800ef205` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_security.csv:11` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L11: forge-20261223T032108Z-cc3ded02,sec-f76bb96be2ea,SEC-CFG-001,unsafe_configuration,medium,verified_configuration_defect,CWE-489,A05:2021 Secu`
- **Reproduction:** Inspect evidence/validation_fixture_run/forge-20261223T032108Z-cc3ded02_security.csv:L11.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Debug mode enabled unconditionally (`DEBUG = True`) in validation_fixture/config/app_settings.py

- **Finding ID:** `sec-990ba61cfdad` | **Rule:** `SEC-CFG-001` | **Classification:** `verified_configuration_defect`
- **Location:** `validation_fixture/config/app_settings.py:3` | **CWE:** `CWE-489` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.
- **Evidence:** `L3: DEBUG = True`
- **Reproduction:** Inspect validation_fixture/config/app_settings.py:L3.
- **Suggested Fix:** Default `DEBUG` to `False` and toggle it only via an explicit environment variable.
- **Verification Method:** Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.

### [MEDIUM] Permissive wildcard CORS policy (`*`) in validation_fixture/config/app_settings.py

- **Finding ID:** `sec-ed75b14cb1a0` | **Rule:** `SEC-WEB-001` | **Classification:** `static_indicator`
- **Location:** `validation_fixture/config/app_settings.py:7` | **CWE:** `CWE-942` | **OWASP:** A05:2021 Security Misconfiguration
- **Explanation:** Allowing all origins (`*`) can permit unintended cross-origin access if sensitive endpoints or credentials are exposed.
- **Evidence:** `L7: "allow_origins": ["*"],`
- **Reproduction:** Inspect CORS middleware configuration at validation_fixture/config/app_settings.py:L7.
- **Suggested Fix:** Restrict `allow_origins` to explicitly trusted origin URLs.
- **Verification Method:** Send a cross-origin request with an untrusted `Origin` header and confirm it is rejected.

### [MEDIUM] Known vulnerable dependency version: `requests==2.28.0` (CVE-2023-32681)

- **Finding ID:** `sec-a235683b575e` | **Rule:** `SEC-DEP-001` | **Classification:** `advisory_match`
- **Location:** `validation_fixture/requirements.txt:1` | **CWE:** `CWE-1395` | **OWASP:** A06:2021 Vulnerable and Outdated Components
- **Explanation:** Requests < 2.31.0 may leak Proxy-Authorization headers to destination servers on redirects. Installed/declared version `2.28.0` is below fixed version `2.31.0`.
- **Evidence:** `validation_fixture/requirements.txt: requests ==2.28.0 (Advisory: CVE-2023-32681)`
- **Reproduction:** Inspect `validation_fixture/requirements.txt` for `requests` and compare against CVE-2023-32681.
- **Suggested Fix:** Upgrade `requests` to version `>=2.31.0` in `validation_fixture/requirements.txt` and re-run tests.
- **Verification Method:** Verify `requests` version is `>=2.31.0` and re-run security inspection.

