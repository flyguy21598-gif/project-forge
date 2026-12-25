"""TypeScript and JavaScript Static Diagnostics Analyzer (Module B Extension).

Detects evidence-based issues in .ts, .tsx, .js, .jsx, .mjs, .cjs files:
- Broken relative imports / require() paths (confirmed)
- Undeclared npm package dependencies missing from package.json (confirmed)
- Empty catch blocks silently swallowing exceptions (confirmed)
- Leftover debugger statements in non-test code (confirmed)
- Unused named ES imports (static_indicator)
"""

from __future__ import annotations

import hashlib
import posixpath
import re
from pathlib import Path

from forge.models import DiagnosticFinding, RepositoryInventory, Severity

JS_TS_LANGUAGES = {"TypeScript", "JavaScript"}

NODE_BUILTINS: set[str] = {
    "assert",
    "async_hooks",
    "buffer",
    "child_process",
    "cluster",
    "console",
    "constants",
    "crypto",
    "dgram",
    "diagnostics_channel",
    "dns",
    "domain",
    "events",
    "fs",
    "http",
    "http2",
    "https",
    "inspector",
    "module",
    "net",
    "os",
    "path",
    "perf_hooks",
    "process",
    "punycode",
    "querystring",
    "readline",
    "repl",
    "stream",
    "string_decoder",
    "sys",
    "test",
    "timers",
    "tls",
    "trace_events",
    "tty",
    "url",
    "util",
    "v8",
    "vm",
    "wasi",
    "worker_threads",
    "zlib",
}

RESOLVE_EXTENSIONS = (
    "",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".d.ts",
    ".json",
    "/index.ts",
    "/index.tsx",
    "/index.js",
    "/index.jsx",
    "/index.mjs",
)

ES_IMPORT_FROM_RE = re.compile(
    r"""^\s*(?:import|export)\s+(?:type\s+)?(?:[\s\S]*?\s+from\s+)?["']([^"'\n]+)["']""",
    re.MULTILINE,
)
REQUIRE_CALL_RE = re.compile(r"""\brequire\s*\(\s*["']([^"'\n]+)["']\s*\)""")
NAMED_IMPORT_RE = re.compile(
    r"""^\s*import\s+(?:type\s+)?\{([^}]+)\}\s+from\s+["']([^"'\n]+)["']""",
    re.MULTILINE,
)
EMPTY_CATCH_RE = re.compile(r"""\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}""")
DEBUGGER_STMT_RE = re.compile(r"""^\s*debugger\s*;?\s*$""", re.MULTILINE)


def _make_js_id(rule_id: str, file_path: str, line_number: int, discriminator: str) -> str:
    raw = f"{rule_id}|{file_path}|{line_number}|{discriminator}"
    return "diag-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _strip_js_comments_preserve_lines(text: str) -> str:
    """Strip // and /* ... */ comments while preserving newline line numbers and string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    quote: str | None = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in {"'", '"', "`"}:
            quote = ch
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _snippet(lines: list[str], lineno: int) -> str:
    if 1 <= lineno <= len(lines):
        return f"L{lineno}: {lines[lineno - 1].strip()[:180]}"
    return ""


def _resolve_relative_js_import(file_path: str, spec: str, repo_files: set[str]) -> bool:
    base_dir = posixpath.dirname(file_path)
    joined = posixpath.normpath(posixpath.join(base_dir, spec))
    for ext in RESOLVE_EXTENSIONS:
        if (joined + ext) in repo_files:
            return True
    # TypeScript ESM convention: import './foo.js' resolves to './foo.ts' or './foo.tsx'
    if joined.endswith(".js"):
        stem = joined[:-3]
        for alt in (".ts", ".tsx", ".mts"):
            if (stem + alt) in repo_files:
                return True
    return False


def _extract_npm_package_name(spec: str) -> str:
    if spec.startswith("@"):
        parts = spec.split("/")
        return "/".join(parts[:2]) if len(parts) >= 2 else spec
    return spec.split("/")[0]


def run_js_ts_diagnostics(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
) -> list[DiagnosticFinding]:
    """Run static diagnostics on all TypeScript and JavaScript files in the repository."""
    findings: list[DiagnosticFinding] = []
    repo_files = {f.path for f in inventory.files}
    declared_npm = {
        d.name.lower() for d in inventory.dependencies if d.ecosystem.lower() == "npm"
    }
    has_package_json = any(Path(f.path).name == "package.json" for f in inventory.files)

    for f in inventory.files:
        if f.language not in JS_TS_LANGUAGES or f.is_binary:
            continue
        raw_text = text_cache.get(f.path, "")
        if not raw_text:
            continue

        lines = raw_text.splitlines()
        cleaned = _strip_js_comments_preserve_lines(raw_text)
        seen_imports: set[tuple[int, str]] = set()

        # 1. ES module imports & CommonJS require()
        for regex in (ES_IMPORT_FROM_RE, REQUIRE_CALL_RE):
            for match in regex.finditer(cleaned):
                spec = match.group(1).strip()
                if not spec:
                    continue
                lineno = _line_of_offset(cleaned, match.start())
                if (lineno, spec) in seen_imports:
                    continue
                seen_imports.add((lineno, spec))

                if spec.startswith("."):
                    if not _resolve_relative_js_import(f.path, spec, repo_files):
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_js_id("DIAG-JS-IMPORT-001", f.path, lineno, spec),
                                rule_id="DIAG-JS-IMPORT-001",
                                category="broken_import",
                                severity=Severity.HIGH,
                                evidence_status="confirmed",
                                file_path=f.path,
                                line_number=lineno,
                                title=f"Broken relative JS/TS import `{spec}` in {f.path}",
                                explanation=(
                                    f"Relative import `{spec}` from `{f.path}` does not resolve to any "
                                    "file or index module in the repository."
                                ),
                                evidence=_snippet(lines, lineno),
                                reproduction=f"Run TypeScript compiler (`tsc --noEmit`) or bundle `{f.path}`.",
                                suggested_fix=f"Fix the relative path `{spec}` or create the missing target module.",
                                verification_method="Re-run `tsc --noEmit` / bundler and PROJECT FORGE diagnostics.",
                            )
                        )
                elif not spec.startswith(("/", "http://", "https://", "node:", "@/", "~/")):
                    pkg_name = _extract_npm_package_name(spec)
                    if (
                        has_package_json
                        and not f.is_test
                        and pkg_name.lower() not in NODE_BUILTINS
                        and pkg_name.lower() not in declared_npm
                    ):
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_js_id("DIAG-JS-DEP-001", f.path, lineno, pkg_name),
                                rule_id="DIAG-JS-DEP-001",
                                category="dependency",
                                severity=Severity.MEDIUM,
                                evidence_status="confirmed",
                                file_path=f.path,
                                line_number=lineno,
                                title=f"Undeclared npm dependency `{pkg_name}` imported in {f.path}",
                                explanation=(
                                    f"Package `{pkg_name}` is imported in `{f.path}` but is not listed "
                                    "in any repository `package.json` (`dependencies` or `devDependencies`)."
                                ),
                                evidence=_snippet(lines, lineno),
                                reproduction=f"Inspect `package.json` for `{pkg_name}` and run a clean `npm ci` build.",
                                suggested_fix=f"Add `{pkg_name}` to `package.json` via `npm install {pkg_name}` or remove the import.",
                                verification_method="Verify `package.json` declares the dependency and production build succeeds.",
                            )
                        )

        # 2. Empty catch blocks
        for match in EMPTY_CATCH_RE.finditer(cleaned):
            lineno = _line_of_offset(cleaned, match.start())
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_js_id("DIAG-JS-ERR-001", f.path, lineno, "empty_catch"),
                    rule_id="DIAG-JS-ERR-001",
                    category="error_handling",
                    severity=Severity.MEDIUM,
                    evidence_status="confirmed",
                    file_path=f.path,
                    line_number=lineno,
                    title=f"Empty `catch` block silently swallows error in {f.path}",
                    explanation="An empty `catch {}` block discards exceptions without logging, recovery, or re-throwing.",
                    evidence=_snippet(lines, lineno),
                    reproduction=f"Inspect exception handling at {f.path}:L{lineno}.",
                    suggested_fix="Log the caught error, handle the failure explicitly, or propagate it to the caller.",
                    verification_method="Update catch block and verify failure behavior in tests.",
                )
            )

        # 3. Leftover debugger statements in non-test source files
        if not f.is_test:
            for match in DEBUGGER_STMT_RE.finditer(cleaned):
                lineno = _line_of_offset(cleaned, match.start())
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_js_id("DIAG-JS-RUNTIME-001", f.path, lineno, "debugger"),
                        rule_id="DIAG-JS-RUNTIME-001",
                        category="runtime_risk",
                        severity=Severity.MEDIUM,
                        evidence_status="confirmed",
                        file_path=f.path,
                        line_number=lineno,
                        title=f"Leftover `debugger` statement in {f.path}",
                        explanation="`debugger` pauses browser or Node.js execution when developer tools are attached.",
                        evidence=_snippet(lines, lineno),
                        reproduction=f"Inspect {f.path}:L{lineno}.",
                        suggested_fix="Remove the `debugger` statement before shipping.",
                        verification_method="Confirm `debugger` is removed and re-run diagnostics.",
                    )
                )

        # 4. Unused named ES imports
        if not f.path.endswith(".d.ts"):
            for match in NAMED_IMPORT_RE.finditer(cleaned):
                lineno = _line_of_offset(cleaned, match.start())
                specifiers = match.group(1)
                rest_of_file = cleaned[: match.start()] + cleaned[match.end() :]
                for raw_part in specifiers.split(","):
                    part = raw_part.strip()
                    if not part:
                        continue
                    part = re.sub(r"^type\s+", "", part)
                    alias_match = re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)$", part)
                    bound = alias_match.group(1) if alias_match else part
                    if not re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", bound):
                        continue
                    if bound.startswith("_"):
                        continue
                    if not re.search(rf"\b{re.escape(bound)}\b", rest_of_file):
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_js_id("DIAG-JS-DEAD-001", f.path, lineno, bound),
                                rule_id="DIAG-JS-DEAD-001",
                                category="dead_code",
                                severity=Severity.LOW,
                                evidence_status="static_indicator",
                                file_path=f.path,
                                line_number=lineno,
                                title=f"Unused JS/TS imported symbol `{bound}` in {f.path}",
                                explanation=f"Imported symbol `{bound}` is not referenced elsewhere in `{f.path}`.",
                                evidence=_snippet(lines, lineno),
                                reproduction=f"Search `{f.path}` for references to `{bound}`.",
                                suggested_fix=f"Remove unused import `{bound}` to keep bundles and modules clean.",
                                verification_method="Remove unused import and run `tsc -b` / build to confirm clean compilation.",
                            )
                        )

    return findings
