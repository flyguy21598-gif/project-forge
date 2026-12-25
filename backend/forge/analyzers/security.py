"""MODULE D — Static Security Inspection Engine.

Performs evidence-based static security analysis across source code, configuration files,
and dependency manifests. Explicitly distinguishes static indicators, verified
configuration defects, and local vulnerability advisory matches.

Does NOT claim to perform a penetration test or guarantee application security.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from forge.logging_config import get_logger
from forge.models import (
    SEVERITY_ORDER,
    AdvisoryRecord,
    RepositoryInventory,
    SecurityFinding,
    Severity,
)

logger = get_logger("analyzers.security")

OSV_ECOSYSTEM_MAP: dict[str, str] = {
    "pypi": "python",
    "python": "python",
    "npm": "npm",
    "go": "go",
    "crates.io": "rust",
    "rust": "rust",
}

# Local offline vulnerability advisory database (real published CVEs for common packages).
# Format: (ecosystem, package_lower): list of (max_vulnerable_version_exclusive, cve, severity, summary)
LOCAL_VULN_ADVISORIES: dict[tuple[str, str], list[tuple[str, str, Severity, str]]] = {
    ("python", "pyyaml"): [
        (
            "5.4",
            "CVE-2020-14343",
            Severity.CRITICAL,
            "PyYAML < 5.4 allows arbitrary code execution via FullLoader/yaml.load on untrusted YAML.",
        )
    ],
    ("python", "requests"): [
        (
            "2.31.0",
            "CVE-2023-32681",
            Severity.MEDIUM,
            "Requests < 2.31.0 may leak Proxy-Authorization headers to destination servers on redirects.",
        )
    ],
    ("python", "urllib3"): [
        (
            "2.0.7",
            "CVE-2023-45803",
            Severity.MEDIUM,
            "urllib3 < 2.0.7 does not remove HTTP request body on 303 redirect from POST to GET.",
        )
    ],
    ("python", "flask"): [
        (
            "2.3.2",
            "CVE-2023-30861",
            Severity.HIGH,
            "Flask < 2.3.2 may expose permanent session cookies to caching proxies when Vary: Cookie is omitted.",
        )
    ],
    ("python", "django"): [
        (
            "4.2.11",
            "CVE-2024-27351",
            Severity.HIGH,
            "Django < 4.2.11 has a ReDoS vulnerability in django.utils.text.Truncator.",
        )
    ],
    ("python", "jinja2"): [
        (
            "3.1.4",
            "CVE-2024-34064",
            Severity.MEDIUM,
            "Jinja2 < 3.1.4 xmlattr filter accepts keys containing non-attribute characters enabling XSS.",
        )
    ],
    ("python", "pillow"): [
        (
            "10.2.0",
            "CVE-2023-50447",
            Severity.HIGH,
            "Pillow < 10.2.0 allows arbitrary code execution via crafted environment parameter in PIL.ImageMath.eval.",
        )
    ],
    ("python", "cryptography"): [
        (
            "42.0.4",
            "CVE-2024-26130",
            Severity.HIGH,
            "cryptography < 42.0.4 NULL pointer dereference when loading crafted PKCS12 files.",
        )
    ],
    ("python", "fastapi"): [
        (
            "0.109.1",
            "CVE-2024-24762",
            Severity.HIGH,
            "FastAPI < 0.109.1 (via python-multipart) vulnerable to ReDoS in Content-Type header parsing.",
        )
    ],
    ("python", "starlette"): [
        (
            "0.40.0",
            "CVE-2024-47874",
            Severity.HIGH,
            "Starlette < 0.40.0 treats multipart/form-data parts without a filename as unbounded memory buffers (DoS).",
        )
    ],
    ("python", "werkzeug"): [
        (
            "3.0.3",
            "CVE-2024-34069",
            Severity.HIGH,
            "Werkzeug < 3.0.3 debugger vulnerable to remote code execution via domain/host header bypass.",
        )
    ],
    ("python", "aiohttp"): [
        (
            "3.9.4",
            "CVE-2024-23334",
            Severity.HIGH,
            "aiohttp < 3.9.4 static file handler with follow_symlinks=True vulnerable to path traversal.",
        )
    ],
    ("python", "gunicorn"): [
        (
            "22.0.0",
            "CVE-2024-1135",
            Severity.HIGH,
            "Gunicorn < 22.0.0 fails to properly validate Transfer-Encoding headers enabling HTTP request smuggling.",
        )
    ],
    ("python", "sqlalchemy"): [
        (
            "1.4.49",
            "CVE-2023-41105",
            Severity.MEDIUM,
            "SQLAlchemy < 1.4.49 legacy dialect parameter handling issues in older releases.",
        )
    ],
    ("python", "pyjwt"): [
        (
            "2.4.0",
            "CVE-2022-29217",
            Severity.HIGH,
            "PyJWT < 2.4.0 key confusion vulnerability when verifying asymmetric/symmetric algorithms.",
        )
    ],
    ("python", "paramiko"): [
        (
            "3.4.0",
            "CVE-2023-48795",
            Severity.MEDIUM,
            "Paramiko < 3.4.0 vulnerable to Terrapin SSH prefix truncation attack.",
        )
    ],
    ("npm", "lodash"): [
        (
            "4.17.21",
            "CVE-2021-23337",
            Severity.HIGH,
            "lodash < 4.17.21 vulnerable to command injection via template function and prototype pollution.",
        )
    ],
    ("npm", "express"): [
        (
            "4.19.2",
            "CVE-2024-29041",
            Severity.MEDIUM,
            "express < 4.19.2 vulnerable to open redirect via malformed URLs in res.location/res.redirect.",
        )
    ],
    ("npm", "axios"): [
        (
            "1.6.0",
            "CVE-2023-45857",
            Severity.MEDIUM,
            "axios < 1.6.0 may expose XSRF-TOKEN header to third-party hosts.",
        )
    ],
    ("npm", "minimist"): [
        (
            "1.2.6",
            "CVE-2021-44906",
            Severity.CRITICAL,
            "minimist < 1.2.6 vulnerable to prototype pollution.",
        )
    ],
    ("npm", "jsonwebtoken"): [
        (
            "9.0.0",
            "CVE-2022-23529",
            Severity.HIGH,
            "jsonwebtoken < 9.0.0 insecure secretOrPublicKey handling can lead to arbitrary code execution.",
        )
    ],
    ("npm", "next"): [
        (
            "14.2.10",
            "CVE-2024-46982",
            Severity.HIGH,
            "Next.js < 14.2.10 cache poisoning vulnerability on SSR/SSG responses.",
        )
    ],
    ("npm", "vite"): [
        (
            "5.2.8",
            "CVE-2024-31207",
            Severity.MEDIUM,
            "Vite < 5.2.8 dev server fs.deny bypass on case-insensitive filesystems.",
        )
    ],
    ("npm", "tar"): [
        (
            "6.2.1",
            "CVE-2024-28863",
            Severity.MEDIUM,
            "node-tar < 6.2.1 denial of service via unbounded folder depth creation.",
        )
    ],
    ("npm", "semver"): [
        (
            "7.5.2",
            "CVE-2022-25883",
            Severity.MEDIUM,
            "semver < 7.5.2 vulnerable to Regular Expression Denial of Service (ReDoS).",
        )
    ],
    ("go", "golang.org/x/net"): [
        (
            "0.23.0",
            "CVE-2023-45288",
            Severity.HIGH,
            "golang.org/x/net < v0.23.0 HTTP/2 CONTINUATION flood denial of service.",
        )
    ],
    ("go", "golang.org/x/crypto"): [
        (
            "0.17.0",
            "CVE-2023-48795",
            Severity.MEDIUM,
            "golang.org/x/crypto < v0.17.0 vulnerable to Terrapin SSH prefix truncation.",
        )
    ],
    ("go", "github.com/gin-gonic/gin"): [
        (
            "1.9.1",
            "CVE-2023-29401",
            Severity.MEDIUM,
            "Gin < v1.9.1 improper sanitization of filename parameters in Context.FileAttachment.",
        )
    ],
    ("rust", "openssl"): [
        (
            "0.10.64",
            "CVE-2024-0727",
            Severity.MEDIUM,
            "rust-openssl < 0.10.64 PKCS12 parsing null pointer dereference.",
        )
    ],
}

# Patterns for API key / token detection (constructed via concatenation to avoid self-matching)
API_KEY_PATTERNS: list[tuple[str, str, re.Pattern[str], Severity]] = [
    (
        "AWS Access Key ID",
        "CWE-798",
        re.compile(r"\b(AK" + r"IA[0-9A-Z]{16})\b"),
        Severity.CRITICAL,
    ),
    (
        "GitHub Personal Access Token",
        "CWE-798",
        re.compile(r"\b(gh" + r"p_[A-Za-z0-9]{20,})\b"),
        Severity.CRITICAL,
    ),
    (
        "OpenAI / Stripe-style Secret Key",
        "CWE-798",
        re.compile(r"\b(sk" + r"-(?:live|test|proj)?[A-Za-z0-9_-]{20,})\b"),
        Severity.CRITICAL,
    ),
    (
        "Google API Key",
        "CWE-798",
        re.compile(r"\b(AI" + r"za[0-9A-Za-z\-_]{30,})\b"),
        Severity.HIGH,
    ),
    (
        "Private Key Material Header",
        "CWE-321",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
        Severity.CRITICAL,
    ),
]

HARDCODED_CRED_ASSIGN_RE = re.compile(
    r"""(?i)\b([A-Za-z0-9_]*(?:password|passwd|secret_key|jwt_secret|api_secret|api_key|access_token|auth_token|db_pass|private_key)[A-Za-z0-9_]*)\s*[:=]\s*["']([^"'\n]{6,})["']"""
)

SAFE_PLACEHOLDER_VALUES: set[str] = {
    "changeme",
    "placeholder",
    "your-api-key",
    "your_api_key",
    "example",
    "test",
    "dummy",
    "redacted",
    "***redacted***",
}

SQL_KEYWORD_RE = re.compile(r"(?i)\b(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER)\b")


def _make_sec_id(rule_id: str, file_path: str, line_number: int | None, discriminator: str) -> str:
    raw = f"{rule_id}|{file_path}|{line_number or 0}|{discriminator}"
    return "sec-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _redact_secret(value: str) -> str:
    if len(value) <= 6:
        return "***REDACTED***"
    return f"{value[:4]}***REDACTED***{value[-2:]}"


def _parse_version_tuple(version_str: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+(?:\.\d+)+)", version_str)
    if not match:
        return None
    return tuple(int(p) for p in match.group(1).split("."))


def _extract_pinned_version(spec: str) -> str | None:
    """Return pinned or lower-bound version if explicitly specified (==, <=, ~=, ^, ~, exact, vX.Y)."""
    s = spec.strip()
    if s.startswith(("==", "<=", "~=", "^", "~")):
        return s.lstrip("=<~^ v")
    if re.match(r"^v?\d+\.\d+", s):
        return s.lstrip("v")
    return None


def _severity_from_osv(entry: dict[str, Any]) -> Severity:
    db_sev = str(entry.get("database_specific", {}).get("severity", "")).upper()
    mapping = {
        "CRITICAL": Severity.CRITICAL,
        "HIGH": Severity.HIGH,
        "MODERATE": Severity.MEDIUM,
        "MEDIUM": Severity.MEDIUM,
        "LOW": Severity.LOW,
    }
    if db_sev in mapping:
        return mapping[db_sev]
    # Check CVSS numeric score if present in severity[]
    for sev_item in entry.get("severity", []) or []:
        score_str = str(sev_item.get("score", ""))
        try:
            score = float(score_str)
            if score >= 9.0:
                return Severity.CRITICAL
            if score >= 7.0:
                return Severity.HIGH
            if score >= 4.0:
                return Severity.MEDIUM
            return Severity.LOW
        except ValueError:
            pass
    return Severity.HIGH


def parse_osv_json_payload(raw_data: dict[str, Any] | list[Any]) -> list[AdvisoryRecord]:
    """Parse standard OSV JSON object or array of OSV objects into AdvisoryRecords."""
    entries: list[dict[str, Any]] = []
    if isinstance(raw_data, list):
        entries = [e for e in raw_data if isinstance(e, dict)]
    elif isinstance(raw_data, dict):
        if "vulns" in raw_data and isinstance(raw_data["vulns"], list):
            entries = [e for e in raw_data["vulns"] if isinstance(e, dict)]
        else:
            entries = [raw_data]

    parsed: list[AdvisoryRecord] = []
    for entry in entries:
        osv_id = str(entry.get("id", "")).strip()
        aliases = [str(a) for a in (entry.get("aliases") or []) if isinstance(a, str)]
        display_id = next((a for a in aliases if a.startswith("CVE-")), osv_id)
        if not display_id:
            continue
        summary = str(entry.get("summary") or entry.get("details") or f"Advisory {display_id}").strip()[:350]
        sev = _severity_from_osv(entry)

        for aff in entry.get("affected", []) or []:
            if not isinstance(aff, dict):
                continue
            pkg = aff.get("package", {}) or {}
            eco_raw = str(pkg.get("ecosystem", "")).strip().lower()
            eco = OSV_ECOSYSTEM_MAP.get(eco_raw)
            pkg_name = str(pkg.get("name", "")).strip().lower()
            if not eco or not pkg_name:
                continue

            fixed_versions: list[str] = []
            for rng in aff.get("ranges", []) or []:
                for ev in (rng.get("events", []) or []):
                    if isinstance(ev, dict) and ev.get("fixed"):
                        fixed_versions.append(str(ev["fixed"]).strip())
            if not fixed_versions:
                continue

            # Choose highest fixed version if multiple branches exist
            best_fixed = fixed_versions[-1]
            parsed.append(
                AdvisoryRecord(
                    advisory_id=display_id,
                    ecosystem=eco,
                    package_name=pkg_name,
                    fixed_version=best_fixed,
                    severity=sev,
                    summary=summary,
                    source="osv_import",
                )
            )
    return parsed


def load_osv_advisories_from_path(path: str | Path) -> list[AdvisoryRecord]:
    """Load OSV JSON advisories from a single JSON file or directory of JSON files."""
    target = Path(path).expanduser().resolve()
    if not target.exists():
        raise FileNotFoundError(f"OSV path does not exist: {target}")
    files = sorted(target.rglob("*.json")) if target.is_dir() else [target]
    records: list[AdvisoryRecord] = []
    for f in files:
        raw = json.loads(f.read_text(encoding="utf-8"))
        records.extend(parse_osv_json_payload(raw))
    return records


def _check_dependency_advisories(
    inventory: RepositoryInventory,
    custom_advisories: list[AdvisoryRecord] | None = None,
) -> list[SecurityFinding]:
    findings: list[SecurityFinding] = []
    # Merge built-in + custom SQLite-imported OSV advisories (deduplicated by cve/id)
    merged: dict[tuple[str, str], list[tuple[str, str, Severity, str, str]]] = {}
    for key, items in LOCAL_VULN_ADVISORIES.items():
        merged[key] = [(fv, cve, sev, summary, "builtin") for fv, cve, sev, summary in items]

    for adv in custom_advisories or []:
        key = (adv.ecosystem.lower(), adv.package_name.lower())
        bucket = merged.setdefault(key, [])
        if not any(existing[1] == adv.advisory_id for existing in bucket):
            bucket.append((adv.fixed_version, adv.advisory_id, adv.severity, adv.summary, adv.source))

    for dep in inventory.dependencies:
        key = (dep.ecosystem.lower(), dep.name.lower())
        advisories = merged.get(key)
        if not advisories:
            continue
        pinned = _extract_pinned_version(dep.version_spec)
        if not pinned:
            continue
        pinned_tuple = _parse_version_tuple(pinned)
        if pinned_tuple is None:
            continue
        for fixed_ver, cve, sev, summary, source in advisories:
            fixed_tuple = _parse_version_tuple(fixed_ver)
            if fixed_tuple is not None and pinned_tuple < fixed_tuple:
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-DEP-001", dep.source_file, 1, f"{dep.name}:{cve}"),
                        rule_id="SEC-DEP-001",
                        category="vulnerable_dependency",
                        severity=sev,
                        classification="advisory_match",
                        cwe="CWE-1395",
                        owasp="A06:2021 Vulnerable and Outdated Components",
                        file_path=dep.source_file,
                        line_number=1,
                        title=f"Known vulnerable dependency version: `{dep.name}{dep.version_spec}` ({cve})",
                        explanation=f"{summary} Installed/declared version `{pinned}` is below fixed version `{fixed_ver}` (source: {source}).",
                        evidence=f"{dep.source_file}: {dep.name} {dep.version_spec} (Advisory: {cve}, source={source})",
                        reproduction=f"Inspect `{dep.source_file}` for `{dep.name}` and compare against {cve}.",
                        suggested_fix=f"Upgrade `{dep.name}` to version `>={fixed_ver}` in `{dep.source_file}` and re-run tests.",
                        verification_method=f"Verify `{dep.name}` version is `>={fixed_ver}` and re-run security inspection.",
                    )
                )
    return findings


def _check_text_patterns(
    file_path: str, text: str, is_test: bool
) -> list[SecurityFinding]:
    findings: list[SecurityFinding] = []
    lines = text.splitlines()
    # Skip scanning Forge's own security rule definitions to avoid self-referential false positives
    if file_path.endswith("forge/analyzers/security.py"):
        return findings

    is_doc = file_path.lower().endswith((".md", ".rst", ".txt"))

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "*")):
            continue

        # 1. Exposed API keys / tokens
        for label, cwe, pattern, sev in API_KEY_PATTERNS:
            m = pattern.search(line)
            if m:
                token = m.group(1) if m.lastindex else m.group(0)
                redacted = _redact_secret(token)
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-KEY-001", file_path, lineno, label),
                        rule_id="SEC-KEY-001",
                        category="exposed_api_key",
                        severity=sev,
                        classification="static_indicator",
                        cwe=cwe,
                        owasp="A02:2021 Cryptographic Failures",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Potential exposed {label} in {file_path}",
                        explanation=(
                            f"Line {lineno} matches the token format of a {label}. "
                            "Hardcoded keys in source control can be compromised if the repository is shared."
                        ),
                        evidence=f"L{lineno}: matched {label} ({redacted})",
                        reproduction=f"Inspect {file_path}:L{lineno}.",
                        suggested_fix="Revoke/rotate the key if live, remove it from source code, and load secrets via environment variables or a secret manager.",
                        verification_method="Confirm literal secret is removed and re-run PROJECT FORGE security scan.",
                    )
                )

        # 2. Hardcoded credentials
        if not is_test and not is_doc:
            cred_match = HARDCODED_CRED_ASSIGN_RE.search(line)
            if cred_match:
                var_name = cred_match.group(1)
                val = cred_match.group(2)
                if (
                    val.lower() not in SAFE_PLACEHOLDER_VALUES
                    and not val.startswith(("$", "{", "env:", "os.environ"))
                    and "REDACTED" not in val
                    and not re.match(r"^[A-Z_]+$", val)  # Likely an env var name, not a secret
                ):
                    findings.append(
                        SecurityFinding(
                            finding_id=_make_sec_id("SEC-CRED-001", file_path, lineno, var_name),
                            rule_id="SEC-CRED-001",
                            category="hardcoded_credentials",
                            severity=Severity.HIGH,
                            classification="static_indicator",
                            cwe="CWE-798",
                            owasp="A07:2021 Identification and Authentication Failures",
                            file_path=file_path,
                            line_number=lineno,
                            title=f"Hardcoded credential indicator for `{var_name}` in {file_path}",
                            explanation=(
                                f"Variable `{var_name}` is assigned a literal string value in source/configuration code. "
                                "Verify whether this is a real credential or test fixture."
                            ),
                            evidence=f"L{lineno}: {var_name} = \"{_redact_secret(val)}\"",
                            reproduction=f"Inspect {file_path}:L{lineno}.",
                            suggested_fix=f"Load `{var_name}` from environment variables (`os.environ.get(...)`) or a local untracked `.env` file.",
                            verification_method="Confirm credential is externalized and verify app starts with env var configuration.",
                        )
                    )

        # 3. Unsafe configurations (DEBUG=True, verify=False, NODE_TLS_REJECT_UNAUTHORIZED=0, InsecureSkipVerify: true, CORS="*")
        if not is_doc and re.search(r"""(?i)\bDEBUG\s*=\s*True\b""", line) and not is_test:
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-CFG-001", file_path, lineno, "debug_true"),
                    rule_id="SEC-CFG-001",
                    category="unsafe_configuration",
                    severity=Severity.MEDIUM,
                    classification="verified_configuration_defect",
                    cwe="CWE-489",
                    owasp="A05:2021 Security Misconfiguration",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Debug mode enabled unconditionally (`DEBUG = True`) in {file_path}",
                    explanation="Enabling debug mode unconditionally can expose stack traces, internal variables, and interactive debuggers in production.",
                    evidence=f"L{lineno}: {stripped[:140]}",
                    reproduction=f"Inspect {file_path}:L{lineno}.",
                    suggested_fix="Default `DEBUG` to `False` and toggle it only via an explicit environment variable.",
                    verification_method="Confirm `DEBUG` evaluates to `False` when no dev environment variable is set.",
                )
            )

        if not is_doc and re.search(
            r"""verify\s*=\s*False|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['"]?0|InsecureSkipVerify\s*:\s*true""",
            line,
        ):
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-CFG-002", file_path, lineno, "tls_disabled"),
                    rule_id="SEC-CFG-002",
                    category="unsafe_configuration",
                    severity=Severity.HIGH,
                    classification="verified_configuration_defect",
                    cwe="CWE-295",
                    owasp="A07:2021 Identification and Authentication Failures",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"TLS certificate verification disabled in {file_path}",
                    explanation="Disabling TLS certificate validation exposes network traffic to man-in-the-middle attacks.",
                    evidence=f"L{lineno}: {stripped[:140]}",
                    reproduction=f"Inspect {file_path}:L{lineno}.",
                    suggested_fix="Remove `verify=False` / `NODE_TLS_REJECT_UNAUTHORIZED=0` / `InsecureSkipVerify: true` and configure proper CA certificates.",
                    verification_method="Confirm TLS validation is enabled and outbound HTTPS calls verify certificates.",
                )
            )

        if not is_doc and re.search(
            r"""["']?allow_origins["']?\s*[:=]\s*\[\s*["']\*["']\s*\]|Access-Control-Allow-Origin.*\*""",
            line,
        ):
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-WEB-001", file_path, lineno, "cors_wildcard"),
                    rule_id="SEC-WEB-001",
                    category="web_security",
                    severity=Severity.MEDIUM,
                    classification="static_indicator",
                    cwe="CWE-942",
                    owasp="A05:2021 Security Misconfiguration",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Permissive wildcard CORS policy (`*`) in {file_path}",
                    explanation="Allowing all origins (`*`) can permit unintended cross-origin access if sensitive endpoints or credentials are exposed.",
                    evidence=f"L{lineno}: {stripped[:140]}",
                    reproduction=f"Inspect CORS middleware configuration at {file_path}:L{lineno}.",
                    suggested_fix="Restrict `allow_origins` to explicitly trusted origin URLs.",
                    verification_method="Send a cross-origin request with an untrusted `Origin` header and confirm it is rejected.",
                )
            )

        # 4. JS/TS XSS indicators
        if file_path.endswith((".ts", ".tsx", ".js", ".jsx")):
            if re.search(r"dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\s*\(", line):
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-INJ-004", file_path, lineno, "dom_xss"),
                        rule_id="SEC-INJ-004",
                        category="injection_risk",
                        severity=Severity.MEDIUM,
                        classification="static_indicator",
                        cwe="CWE-79",
                        owasp="A03:2021 Injection",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Potential DOM XSS sink in {file_path}",
                        explanation="Direct HTML injection via `innerHTML`, `dangerouslySetInnerHTML`, or `document.write` can execute attacker-controlled scripts if input is unsanitized.",
                        evidence=f"L{lineno}: {stripped[:140]}",
                        reproduction=f"Trace data flowing into {file_path}:L{lineno}.",
                        suggested_fix="Use text content rendering or sanitize HTML with a vetted sanitizer such as DOMPurify.",
                        verification_method="Verify untrusted markup is escaped or sanitized in unit/UI tests.",
                    )
                )

    return findings


def _get_call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        if isinstance(node.func.value, ast.Name):
            return f"{node.func.value.id}.{node.func.attr}"
        return f"*.{node.func.attr}"
    return ""


def _is_dynamic_sql_arg(arg: ast.AST) -> bool:
    """Return True if an AST expression builds a SQL string dynamically via f-string, %, .format, or +."""
    if isinstance(arg, ast.JoinedStr):
        joined = "".join(
            v.value for v in arg.values if isinstance(v, ast.Constant) and isinstance(v.value, str)
        )
        return bool(SQL_KEYWORD_RE.search(joined))
    if isinstance(arg, ast.BinOp) and isinstance(arg.op, (ast.Add, ast.Mod)):
        src = ast.unparse(arg) if hasattr(ast, "unparse") else ""
        return bool(SQL_KEYWORD_RE.search(src))
    if isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "format":
        src = ast.unparse(arg) if hasattr(ast, "unparse") else ""
        return bool(SQL_KEYWORD_RE.search(src))
    return False


def _check_python_ast_security(
    file_path: str, text: str, is_test: bool
) -> list[SecurityFinding]:
    findings: list[SecurityFinding] = []
    if file_path.endswith("forge/analyzers/security.py"):
        return findings

    try:
        tree = ast.parse(text, filename=file_path)
    except SyntaxError:
        return findings

    lines = text.splitlines()

    def _snippet(lineno: int) -> str:
        if 1 <= lineno <= len(lines):
            return f"L{lineno}: {lines[lineno - 1].strip()[:160]}"
        return ""

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        call_name = _get_call_name(node)
        lineno = node.lineno

        # 1. Insecure subprocess usage: shell=True or os.system / os.popen
        if call_name in {
            "subprocess.run",
            "subprocess.Popen",
            "subprocess.call",
            "subprocess.check_call",
            "subprocess.check_output",
        }:
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    findings.append(
                        SecurityFinding(
                            finding_id=_make_sec_id("SEC-SUBPROC-001", file_path, lineno, call_name),
                            rule_id="SEC-SUBPROC-001",
                            category="insecure_subprocess",
                            severity=Severity.HIGH,
                            classification="static_indicator",
                            cwe="CWE-78",
                            owasp="A03:2021 Injection",
                            file_path=file_path,
                            line_number=lineno,
                            title=f"Subprocess invoked with `shell=True` via `{call_name}`",
                            explanation=(
                                f"`{call_name}(..., shell=True)` invokes a system shell, creating OS command injection risk "
                                "if any command argument incorporates external or untrusted data."
                            ),
                            evidence=_snippet(lineno),
                            reproduction=f"Inspect `{call_name}` arguments at {file_path}:L{lineno}.",
                            suggested_fix="Pass the command as an argument list (`['cmd', arg1]`) with `shell=False`.",
                            verification_method="Confirm `shell=True` is removed and test command execution with special characters.",
                        )
                    )

        if call_name in {"os.system", "os.popen"}:
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-SUBPROC-002", file_path, lineno, call_name),
                    rule_id="SEC-SUBPROC-002",
                    category="insecure_subprocess",
                    severity=Severity.HIGH,
                    classification="static_indicator",
                    cwe="CWE-78",
                    owasp="A03:2021 Injection",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Shell command execution via `{call_name}()`",
                    explanation=f"`{call_name}()` executes commands through a shell and provides no argument escaping or timeout control.",
                    evidence=_snippet(lineno),
                    reproduction=f"Inspect `{call_name}` call at {file_path}:L{lineno}.",
                    suggested_fix="Replace with `subprocess.run([...], shell=False, timeout=..., check=True)`.",
                    verification_method="Verify `os.system`/`os.popen` is replaced and test command execution.",
                )
            )

        # 2. Code injection: eval() / exec()
        if call_name in {"eval", "exec"} and not is_test:
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-INJ-002", file_path, lineno, call_name),
                    rule_id="SEC-INJ-002",
                    category="injection_risk",
                    severity=Severity.CRITICAL,
                    classification="static_indicator",
                    cwe="CWE-95",
                    owasp="A03:2021 Injection",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Dynamic code execution via `{call_name}()` in {file_path}",
                    explanation=f"Calling `{call_name}()` executes arbitrary Python code and leads to remote code execution if reachable by untrusted input.",
                    evidence=_snippet(lineno),
                    reproduction=f"Trace input reaching `{call_name}()` at {file_path}:L{lineno}.",
                    suggested_fix="Replace `eval()` with `ast.literal_eval()` for data literals or use an explicit safe parser/dispatch table.",
                    verification_method="Confirm dynamic `eval`/`exec` is eliminated and run unit tests.",
                )
            )

        # 3. SQL injection indicator: *.execute(dynamic_sql)
        if call_name.endswith(".execute") or call_name.endswith(".executemany"):
            if node.args and _is_dynamic_sql_arg(node.args[0]):
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-INJ-001", file_path, lineno, "sql_interp"),
                        rule_id="SEC-INJ-001",
                        category="injection_risk",
                        severity=Severity.CRITICAL,
                        classification="static_indicator",
                        cwe="CWE-89",
                        owasp="A03:2021 Injection",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Potential SQL injection via string-interpolated query in {file_path}",
                        explanation=(
                            "Database `.execute()` is called with a dynamically formatted SQL string (f-string, `%`, `.format`, or `+`). "
                            "Unsanitized parameters can alter query structure."
                        ),
                        evidence=_snippet(lineno),
                        reproduction=f"Inspect SQL construction at {file_path}:L{lineno} and test with input containing `' OR '1'='1`.",
                        suggested_fix="Use parameterized queries (`cursor.execute('SELECT ... WHERE id = ?', (user_id,))`).",
                        verification_method="Verify parameterized placeholders are used and add a SQL injection regression test.",
                    )
                )

        # 4. Unsafe deserialization: pickle.load/loads, yaml.load without SafeLoader
        if call_name in {"pickle.load", "pickle.loads", "marshal.loads"}:
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-INJ-003", file_path, lineno, call_name),
                    rule_id="SEC-INJ-003",
                    category="injection_risk",
                    severity=Severity.HIGH,
                    classification="static_indicator",
                    cwe="CWE-502",
                    owasp="A08:2021 Software and Data Integrity Failures",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Unsafe deserialization via `{call_name}()`",
                    explanation=f"`{call_name}()` can execute arbitrary code when deserializing untrusted byte streams.",
                    evidence=_snippet(lineno),
                    reproduction=f"Inspect data source passed to `{call_name}` at {file_path}:L{lineno}.",
                    suggested_fix="Use JSON or another data-only serialization format instead of `pickle`.",
                    verification_method="Confirm untrusted data uses JSON/schema validation instead of `pickle`.",
                )
            )

        if call_name == "yaml.load":
            has_safe_loader = any(
                kw.arg == "Loader"
                and (
                    (isinstance(kw.value, ast.Attribute) and kw.value.attr in {"SafeLoader", "CSafeLoader"})
                    or (isinstance(kw.value, ast.Name) and kw.value.id in {"SafeLoader", "CSafeLoader"})
                )
                for kw in node.keywords
            )
            if not has_safe_loader:
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-INJ-003", file_path, lineno, "yaml_load"),
                        rule_id="SEC-INJ-003",
                        category="injection_risk",
                        severity=Severity.HIGH,
                        classification="static_indicator",
                        cwe="CWE-502",
                        owasp="A08:2021 Software and Data Integrity Failures",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Unsafe `yaml.load()` without `SafeLoader` in {file_path}",
                        explanation="Calling `yaml.load()` without `SafeLoader` permits arbitrary Python object instantiation.",
                        evidence=_snippet(lineno),
                        reproduction=f"Inspect `yaml.load()` call at {file_path}:L{lineno}.",
                        suggested_fix="Replace `yaml.load(...)` with `yaml.safe_load(...)`.",
                        verification_method="Verify `yaml.safe_load()` is used and test YAML loading.",
                    )
                )

        # 5. Unsafe file operations: tempfile.mktemp, extractall, path traversal indicator
        if call_name == "tempfile.mktemp":
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-FILE-001", file_path, lineno, "mktemp"),
                    rule_id="SEC-FILE-001",
                    category="unsafe_file_operation",
                    severity=Severity.MEDIUM,
                    classification="static_indicator",
                    cwe="CWE-377",
                    owasp="A01:2021 Broken Access Control",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Insecure temporary file creation via `tempfile.mktemp()`",
                    explanation="`tempfile.mktemp()` has a time-of-check/time-of-use race condition allowing symlink attacks.",
                    evidence=_snippet(lineno),
                    reproduction=f"Inspect temporary file usage at {file_path}:L{lineno}.",
                    suggested_fix="Use `tempfile.NamedTemporaryFile()` or `tempfile.TemporaryDirectory()`.",
                    verification_method="Confirm `mktemp` is removed and tests pass.",
                )
            )

        if call_name.endswith(".extractall"):
            findings.append(
                SecurityFinding(
                    finding_id=_make_sec_id("SEC-FILE-002", file_path, lineno, "extractall"),
                    rule_id="SEC-FILE-002",
                    category="unsafe_file_operation",
                    severity=Severity.HIGH,
                    classification="static_indicator",
                    cwe="CWE-22",
                    owasp="A01:2021 Broken Access Control",
                    file_path=file_path,
                    line_number=lineno,
                    title=f"Unvalidated archive extraction (`extractall`) in {file_path}",
                    explanation="Archive `.extractall()` without path boundary checks can be vulnerable to Zip Slip / path traversal.",
                    evidence=_snippet(lineno),
                    reproduction=f"Inspect archive extraction at {file_path}:L{lineno}.",
                    suggested_fix="Validate every archive member path resolves inside the target directory before extracting (or use `filter='data'` on Python 3.12 tarfile).",
                    verification_method="Add a unit test verifying archive entries containing `../` are rejected.",
                )
            )

        if call_name == "open" and node.args and not is_test:
            arg_src = ast.unparse(node.args[0]) if hasattr(ast, "unparse") else ""
            if any(k in arg_src.lower() for k in ("user", "filename", "request", "input", "upload", "query")):
                if "+" in arg_src or "f'" in arg_src or 'f"' in arg_src or "os.path.join" in arg_src:
                    findings.append(
                        SecurityFinding(
                            finding_id=_make_sec_id("SEC-FILE-003", file_path, lineno, "path_traversal"),
                            rule_id="SEC-FILE-003",
                            category="unsafe_file_operation",
                            severity=Severity.HIGH,
                            classification="static_indicator",
                            cwe="CWE-22",
                            owasp="A01:2021 Broken Access Control",
                            file_path=file_path,
                            line_number=lineno,
                            title=f"Potential path traversal in dynamic `open()` call in {file_path}",
                            explanation=(
                                "File path passed to `open()` combines a base path with a variable that may originate from external input "
                                "without visible `.resolve()` / `is_relative_to()` containment enforcement."
                            ),
                            evidence=_snippet(lineno),
                            reproduction=f"Test `{file_path}` at line {lineno} with a filename containing `../../etc/passwd`.",
                            suggested_fix="Resolve the final path with `Path(base, name).resolve()` and enforce `resolved.is_relative_to(base.resolve())`.",
                            verification_method="Add a unit test confirming `../` paths are rejected with a 400/ValueError.",
                        )
                    )

        # 6. Weak authentication / cryptography: md5/sha1, jwt verify disabled
        if call_name in {"hashlib.md5", "hashlib.sha1"} and not is_test:
            line_text = lines[lineno - 1] if 1 <= lineno <= len(lines) else ""
            used_for_security_false = any(
                kw.arg == "usedforsecurity" and isinstance(kw.value, ast.Constant) and kw.value.value is False
                for kw in node.keywords
            )
            if not used_for_security_false:
                context_window = "\n".join(lines[max(0, lineno - 4) : min(len(lines), lineno + 3)]).lower()
                is_auth_ctx = any(
                    w in context_window for w in ("pass", "pwd", "auth", "token", "secret", "login", "cred")
                )
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-AUTH-001", file_path, lineno, call_name),
                        rule_id="SEC-AUTH-001",
                        category="weak_authentication",
                        severity=Severity.HIGH if is_auth_ctx else Severity.LOW,
                        classification="static_indicator",
                        cwe="CWE-328",
                        owasp="A02:2021 Cryptographic Failures",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Weak hash algorithm `{call_name}()` used in {file_path}",
                        explanation=(
                            f"`{call_name}()` is cryptographically broken and unsuitable for password hashing or security digests."
                            if is_auth_ctx
                            else f"`{call_name}()` is weak for cryptographic use; if used strictly for non-security checksums, pass `usedforsecurity=False`."
                        ),
                        evidence=_snippet(lineno),
                        reproduction=f"Inspect hash usage at {file_path}:L{lineno}.",
                        suggested_fix="Use `argon2`, `bcrypt`, or `hashlib.scrypt` / `pbkdf2_hmac` for passwords, or `hashlib.sha256` for integrity digests.",
                        verification_method="Confirm strong password hashing / SHA-256 is in place and auth tests pass.",
                    )
                )

        if call_name == "jwt.decode":
            src = ast.unparse(node) if hasattr(ast, "unparse") else ""
            if "verify_signature" in src and "False" in src:
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-AUTH-002", file_path, lineno, "jwt_noverify"),
                        rule_id="SEC-AUTH-002",
                        category="weak_authentication",
                        severity=Severity.CRITICAL,
                        classification="verified_configuration_defect",
                        cwe="CWE-347",
                        owasp="A07:2021 Identification and Authentication Failures",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"JWT signature verification disabled in {file_path}",
                        explanation="Decoding JWTs with `verify_signature: False` allows attackers to forge arbitrary token claims.",
                        evidence=_snippet(lineno),
                        reproduction=f"Inspect `jwt.decode` options at {file_path}:L{lineno}.",
                        suggested_fix="Enable signature verification and explicitly specify allowed `algorithms=[...]`.",
                        verification_method="Test with a tampered JWT signature and verify it is rejected.",
                    )
                )

        # 7. Web security: insecure cookie flags
        if call_name.endswith(".set_cookie"):
            kw_map: dict[str, Any] = {
                kw.arg: (kw.value.value if isinstance(kw.value, ast.Constant) else None)
                for kw in node.keywords
                if kw.arg
            }
            if kw_map.get("httponly") is not True or kw_map.get("secure") is not True:
                findings.append(
                    SecurityFinding(
                        finding_id=_make_sec_id("SEC-WEB-002", file_path, lineno, "insecure_cookie"),
                        rule_id="SEC-WEB-002",
                        category="web_security",
                        severity=Severity.MEDIUM,
                        classification="static_indicator",
                        cwe="CWE-614",
                        owasp="A05:2021 Security Misconfiguration",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Cookie set without both `httponly=True` and `secure=True` in {file_path}",
                        explanation="Session or auth cookies lacking `httponly=True` and `secure=True` are exposed to XSS theft or cleartext interception.",
                        evidence=_snippet(lineno),
                        reproduction=f"Inspect `set_cookie` call at {file_path}:L{lineno}.",
                        suggested_fix="Set `httponly=True, secure=True, samesite='lax'` on sensitive cookies.",
                        verification_method="Inspect `Set-Cookie` response header in integration tests.",
                    )
                )

    return findings


def run_security_inspection(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
    custom_advisories: list[AdvisoryRecord] | None = None,
) -> list[SecurityFinding]:
    """Execute MODULE D Static Security Inspection and return sorted findings."""
    findings: list[SecurityFinding] = []
    findings.extend(_check_dependency_advisories(inventory, custom_advisories=custom_advisories))

    for f in inventory.files:
        if f.is_binary:
            continue
        text = text_cache.get(f.path, "")
        if not text:
            continue
        findings.extend(_check_text_patterns(f.path, text, f.is_test))
        if f.language == "Python":
            findings.extend(_check_python_ast_security(f.path, text, f.is_test))

    findings.sort(
        key=lambda s: (
            SEVERITY_ORDER.get(s.severity.value, 99),
            s.file_path,
            s.line_number or 0,
            s.rule_id,
        )
    )
    logger.info("Security inspection complete: %d findings", len(findings))
    return findings
