"""Go Static Diagnostics Analyzer (Module B Extension — Resolves Issue #16).

Detects evidence-based issues in .go source files:
- Discarded error return values (`_, _ = ...` or `_ = os.WriteFile/Remove/Close/json.Unmarshal`)
- Empty `if err != nil {}` error-swallowing blocks
- Library `panic(...)` calls in non-main packages
- Unused Go imports (static package-identifier check)
- `http.ListenAndServe(...)` without explicit server timeouts (Slowloris hazard)
"""

from __future__ import annotations

import hashlib
import re

from forge.models import DiagnosticFinding, RepositoryInventory, Severity

GO_PKG_RE = re.compile(r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)
GO_EMPTY_ERR_RE = re.compile(r"""if\s+err\s*!=\s*nil\s*\{\s*\}""")
GO_IGNORED_ERR_RE = re.compile(
    r"""^\s*(?:_\s*=\s*|[^=\n]+,\s*_\s*=\s*)(?:os\.(?:WriteFile|Remove|RemoveAll|MkdirAll|Chmod)|json\.(?:Unmarshal|Marshal)|io\.Copy|filepath\.Walk|db\.(?:Exec|Query)|tx\.Commit)\s*\(""",
    re.MULTILINE,
)
GO_PANIC_RE = re.compile(r"""\bpanic\s*\(""")
GO_HTTP_LISTEN_RE = re.compile(r"""\bhttp\.ListenAndServe(?:TLS)?\s*\(""")
GO_SINGLE_IMPORT_RE = re.compile(r"""^\s*import\s+(?:([A-Za-z_][A-Za-z0-9_]*|\.|_)\s+)?\"([^\"]+)\"""", re.MULTILINE)
GO_BLOCK_IMPORT_RE = re.compile(r"""^\s*import\s*\(([\s\S]*?)\)""", re.MULTILINE)
GO_IMPORT_LINE_RE = re.compile(r"""^\s*(?:([A-Za-z_][A-Za-z0-9_]*|\.|_)\s+)?\"([^\"]+)\"""")


def _make_go_id(rule_id: str, file_path: str, line_number: int, discriminator: str) -> str:
    raw = f"{rule_id}|{file_path}|{line_number}|{discriminator}"
    return "diag-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _snippet(lines: list[str], lineno: int) -> str:
    if 1 <= lineno <= len(lines):
        return f"L{lineno}: {lines[lineno - 1].strip()[:180]}"
    return ""


def _strip_go_comments(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    in_quote: str | None = None
    while i < n:
        ch = text[i]
        if in_quote:
            out.append(ch)
            if in_quote == '"' and ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in {'"', "`"}:
            in_quote = ch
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


def run_go_diagnostics(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
) -> list[DiagnosticFinding]:
    """Run static diagnostics on all Go source files."""
    findings: list[DiagnosticFinding] = []

    for f in inventory.files:
        if f.language != "Go" or f.is_binary:
            continue
        raw = text_cache.get(f.path, "")
        if not raw:
            continue
        lines = raw.splitlines()
        cleaned = _strip_go_comments(raw)

        pkg_match = GO_PKG_RE.search(cleaned)
        pkg_name = pkg_match.group(1) if pkg_match else ""

        # 1. Empty `if err != nil {}` block
        for m in GO_EMPTY_ERR_RE.finditer(cleaned):
            lineno = _line_of(cleaned, m.start())
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_go_id("DIAG-GO-ERR-002", f.path, lineno, "empty_err"),
                    rule_id="DIAG-GO-ERR-002",
                    category="error_handling",
                    severity=Severity.HIGH,
                    evidence_status="confirmed",
                    file_path=f.path,
                    line_number=lineno,
                    title=f"Empty `if err != nil {{}}` swallows error in {f.path}",
                    explanation="Error check explicitly discards the non-nil error without returning, logging, or handling it.",
                    evidence=_snippet(lines, lineno),
                    reproduction=f"Inspect error branch at {f.path}:L{lineno}.",
                    suggested_fix="Return the wrapped error (`return fmt.Errorf(\"...: %w\", err)`) or log and handle it explicitly.",
                    verification_method="Run `go vet ./...` and unit tests covering the error branch.",
                )
            )

        # 2. Explicitly ignored error return on critical stdlib/DB calls
        for m in GO_IGNORED_ERR_RE.finditer(cleaned):
            lineno = _line_of(cleaned, m.start())
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_go_id("DIAG-GO-ERR-001", f.path, lineno, "ignored_err"),
                    rule_id="DIAG-GO-ERR-001",
                    category="error_handling",
                    severity=Severity.MEDIUM,
                    evidence_status="confirmed",
                    file_path=f.path,
                    line_number=lineno,
                    title=f"Unchecked/discarded error return via `_` in {f.path}",
                    explanation="Assigning an error return from I/O, JSON, or database calls to `_` hides runtime failures.",
                    evidence=_snippet(lines, lineno),
                    reproduction=f"Inspect discarded error return at {f.path}:L{lineno}.",
                    suggested_fix="Capture `err` and handle or propagate it to the caller.",
                    verification_method="Confirm error is checked and verified by `go test ./...`.",
                )
            )

        # 3. panic() in non-main library packages
        if not f.is_test and pkg_name and pkg_name != "main":
            for m in GO_PANIC_RE.finditer(cleaned):
                lineno = _line_of(cleaned, m.start())
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_go_id("DIAG-GO-RUNTIME-001", f.path, lineno, "lib_panic"),
                        rule_id="DIAG-GO-RUNTIME-001",
                        category="runtime_risk",
                        severity=Severity.MEDIUM,
                        evidence_status="static_indicator",
                        file_path=f.path,
                        line_number=lineno,
                        title=f"`panic()` invoked in library package `{pkg_name}` ({f.path})",
                        explanation="Calling `panic()` in non-main library packages crashes caller processes instead of returning recoverable errors.",
                        evidence=_snippet(lines, lineno),
                        reproduction=f"Inspect `panic()` call at {f.path}:L{lineno}.",
                        suggested_fix="Return an `error` value instead of panicking in reusable library functions.",
                        verification_method="Refactor to return `error` and test error handling via `go test ./...`.",
                    )
                )

        # 4. http.ListenAndServe without explicit server timeouts
        if not f.is_test:
            for m in GO_HTTP_LISTEN_RE.finditer(cleaned):
                lineno = _line_of(cleaned, m.start())
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_go_id("DIAG-GO-PERF-001", f.path, lineno, "no_http_timeout"),
                        rule_id="DIAG-GO-PERF-001",
                        category="performance",
                        severity=Severity.MEDIUM,
                        evidence_status="static_indicator",
                        file_path=f.path,
                        line_number=lineno,
                        title=f"`http.ListenAndServe` uses default server without timeouts in {f.path}",
                        explanation="`http.ListenAndServe` leaves `ReadHeaderTimeout`, `ReadTimeout`, and `WriteTimeout` unset, exposing the server to Slowloris connection exhaustion.",
                        evidence=_snippet(lines, lineno),
                        reproduction=f"Inspect HTTP listener setup at {f.path}:L{lineno}.",
                        suggested_fix="Instantiate `&http.Server{Addr: ..., Handler: ..., ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second}`.",
                        verification_method="Confirm `http.Server` configures explicit timeouts and passes `go test ./...`.",
                    )
                )

        # 5. Unused Go imports
        imports: list[tuple[int, str, str]] = []
        import_spans: list[tuple[int, int]] = []
        for bm in GO_BLOCK_IMPORT_RE.finditer(cleaned):
            import_spans.append((bm.start(), bm.end()))
            block_start_line = _line_of(cleaned, bm.start())
            for offset_idx, imp_line in enumerate(bm.group(1).splitlines()):
                lm = GO_IMPORT_LINE_RE.match(imp_line)
                if lm:
                    alias, pkg_path = lm.group(1), lm.group(2)
                    if alias in {"_", "."}:
                        continue
                    ident = alias or pkg_path.rstrip("/").split("/")[-1]
                    if re.match(r"^v\d+$", ident) and "/" in pkg_path:
                        ident = pkg_path.rstrip("/").split("/")[-2]
                    imports.append((block_start_line + offset_idx, ident, pkg_path))

        for sm in GO_SINGLE_IMPORT_RE.finditer(cleaned):
            import_spans.append((sm.start(), sm.end()))
            alias, pkg_path = sm.group(1), sm.group(2)
            if alias in {"_", "."}:
                continue
            ident = alias or pkg_path.rstrip("/").split("/")[-1]
            imports.append((_line_of(cleaned, sm.start()), ident, pkg_path))

        if imports:
            body_parts: list[str] = []
            last = 0
            for s_idx, e_idx in sorted(import_spans):
                body_parts.append(cleaned[last:s_idx])
                last = e_idx
            body_parts.append(cleaned[last:])
            body_text = "".join(body_parts)

            for lineno, ident, pkg_path in imports:
                if not re.search(rf"\b{re.escape(ident)}\s*\.", body_text):
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_go_id("DIAG-GO-DEAD-001", f.path, lineno, pkg_path),
                            rule_id="DIAG-GO-DEAD-001",
                            category="dead_code",
                            severity=Severity.HIGH,
                            evidence_status="static_indicator",
                            file_path=f.path,
                            line_number=lineno,
                            title=f"Potentially unused Go import `\"{pkg_path}\"` in {f.path}",
                            explanation=f"Imported package identifier `{ident}` has no `{ident}.` references in `{f.path}` (unused imports fail Go compilation).",
                            evidence=_snippet(lines, lineno),
                            reproduction=f"Run `go build ./...` to verify unused import error in `{f.path}`.",
                            suggested_fix=f"Remove unused import `\"{pkg_path}\"` or use `_ \"{pkg_path}\"` if imported solely for side effects.",
                            verification_method="Run `go build ./...` and confirm clean compilation.",
                        )
                    )

    return findings
