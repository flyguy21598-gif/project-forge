"""MODULE B — Automated Code Diagnostics Engine.

Performs evidence-based static diagnostics across repositories:
- Syntax problems (confirmed via AST parser)
- Broken imports (confirmed relative / unresolved imports)
- Dependency inconsistencies (undeclared, unpinned, conflicting)
- Configuration errors (confirmed JSON/TOML/YAML/INI parse failures)
- Potential runtime failures (mutable defaults, div-by-zero, unclosed open)
- Code duplication (from Repository Inventory duplicate blocks)
- Maintainability problems (cyclomatic complexity, long functions)
- Dead code indicators (unreachable statements, unused imports, unreferenced functions)
- Missing error handling (bare except, swallowed exceptions, unprotected I/O)
- Inadequate test coverage (untested source modules)
- Potential performance bottlenecks (deep nested loops, regex in loop, loop string concat)
"""

from __future__ import annotations

import ast
import configparser
import hashlib
import importlib.util
import json
import re
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

import yaml

from forge.config import AnalysisConfig
from forge.logging_config import get_logger
from forge.models import (
    SEVERITY_ORDER,
    DiagnosticFinding,
    RepositoryInventory,
    Severity,
)

logger = get_logger("analyzers.diagnostics")

# Well-known PyPI package name -> Python import module name mappings
PACKAGE_IMPORT_ALIASES: dict[str, set[str]] = {
    "pyyaml": {"yaml"},
    "pillow": {"PIL"},
    "beautifulsoup4": {"bs4"},
    "scikit-learn": {"sklearn"},
    "python-dotenv": {"dotenv"},
    "python-dateutil": {"dateutil"},
    "python-multipart": {"multipart"},
    "opencv-python": {"cv2"},
    "pyjwt": {"jwt"},
    "pycryptodome": {"Crypto"},
    "psycopg2-binary": {"psycopg2"},
    "mysqlclient": {"MySQLdb"},
    "attrs": {"attr", "attrs"},
    "typing-extensions": {"typing_extensions"},
    "pydantic-settings": {"pydantic_settings"},
    "uvicorn": {"uvicorn"},
    "fastapi": {"fastapi"},
    "starlette": {"starlette"},
    "httpx": {"httpx"},
    "pytest": {"pytest"},
}


def _make_finding_id(rule_id: str, file_path: str, line_number: int | None, discriminator: str) -> str:
    raw = f"{rule_id}|{file_path}|{line_number or 0}|{discriminator}"
    return "diag-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def _get_line_snippet(text: str, line_number: int | None, context: int = 0) -> str:
    if not line_number or line_number < 1:
        return ""
    lines = text.splitlines()
    start = max(0, line_number - 1 - context)
    end = min(len(lines), line_number + context)
    return "\n".join(f"L{i + 1}: {lines[i]}" for i in range(start, end))


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name.strip().lower())


def _collect_local_python_modules(inventory: RepositoryInventory) -> tuple[set[str], set[str]]:
    """Return (top_level_names, full_dotted_paths) of Python modules present in repo."""
    top_levels: set[str] = set()
    dotted_paths: set[str] = set()
    root_prefixes = ("src/", "backend/", "app/", "lib/", "packages/")

    for f in inventory.files:
        if not f.path.endswith(".py"):
            continue
        p = f.path
        variants = [p]
        for prefix in root_prefixes:
            if p.startswith(prefix):
                variants.append(p[len(prefix) :])

        for variant in variants:
            parts = variant[:-3].split("/")
            if parts[-1] == "__init__":
                parts = parts[:-1]
            if not parts:
                continue
            top_levels.add(parts[0])
            for i in range(1, len(parts) + 1):
                dotted_paths.add(".".join(parts[:i]))

    return top_levels, dotted_paths


def _collect_declared_python_imports(inventory: RepositoryInventory) -> set[str]:
    declared: set[str] = set()
    for dep in inventory.dependencies:
        if dep.ecosystem != "python":
            continue
        low = dep.name.lower()
        declared.add(_normalize_pkg_name(low))
        declared.add(low.split("-")[0])
        for alias in PACKAGE_IMPORT_ALIASES.get(low, set()):
            declared.add(alias.lower())
    return declared


def _compute_cyclomatic_complexity(node: ast.AST) -> int:
    """Calculate McCabe cyclomatic complexity for a single Python function without double-counting nested functions."""
    complexity = 1
    stack = list(ast.iter_child_nodes(node))
    while stack:
        child = stack.pop()
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(
            child,
            (
                ast.If,
                ast.While,
                ast.For,
                ast.AsyncFor,
                ast.ExceptHandler,
                ast.With,
                ast.AsyncWith,
                ast.IfExp,
            ),
        ):
            complexity += 1
        elif isinstance(child, ast.BoolOp):
            complexity += max(0, len(child.values) - 1)
        elif isinstance(child, ast.comprehension):
            complexity += 1 + len(child.ifs)
        elif hasattr(ast, "MatchCase") and isinstance(child, ast.MatchCase):
            complexity += 1
        stack.extend(ast.iter_child_nodes(child))
    return complexity


def _strip_jsonc(text: str) -> str:
    """Strip /* ... */ and // comments (outside strings) and trailing commas for JSONC files."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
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
    cleaned = "".join(out)
    return re.sub(r",(\s*[}\]])", r"\1", cleaned)


def _check_config_files(
    inventory: RepositoryInventory, text_cache: dict[str, str]
) -> list[DiagnosticFinding]:
    findings: list[DiagnosticFinding] = []
    for f in inventory.files:
        if f.is_binary:
            continue
        text = text_cache.get(f.path, "")
        name = Path(f.path).name.lower()
        suffix = Path(f.path).suffix.lower()

        if suffix == ".json":
            is_jsonc = name.startswith(("tsconfig", "jsconfig")) or ".vscode/" in f.path
            parse_target = _strip_jsonc(text) if is_jsonc else text
            try:
                json.loads(parse_target)
            except json.JSONDecodeError as exc:
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-CONFIG-001", f.path, exc.lineno, exc.msg),
                        rule_id="DIAG-CONFIG-001",
                        category="configuration",
                        severity=Severity.HIGH,
                        evidence_status="confirmed",
                        file_path=f.path,
                        line_number=exc.lineno,
                        title=f"Invalid JSON syntax in {f.path}",
                        explanation=f"JSON parser failed at line {exc.lineno}, column {exc.colno}: {exc.msg}.",
                        evidence=_get_line_snippet(text, exc.lineno, context=1) or str(exc),
                        reproduction=f"python3 -m json.tool {f.path}",
                        suggested_fix="Correct the JSON syntax error (check trailing commas, quotes, or brackets).",
                        verification_method=f"Run `python3 -m json.tool {f.path}` and confirm exit code 0.",
                    )
                )

        elif suffix == ".toml":
            try:
                tomllib.loads(text)
            except tomllib.TOMLDecodeError as exc:
                line_match = re.search(r"line (\d+)", str(exc))
                lineno = int(line_match.group(1)) if line_match else 1
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-CONFIG-002", f.path, lineno, str(exc)),
                        rule_id="DIAG-CONFIG-002",
                        category="configuration",
                        severity=Severity.HIGH,
                        evidence_status="confirmed",
                        file_path=f.path,
                        line_number=lineno,
                        title=f"Invalid TOML configuration in {f.path}",
                        explanation=f"TOML parser failed: {exc}",
                        evidence=_get_line_snippet(text, lineno, context=1) or str(exc),
                        reproduction=f"python3 -c \"import tomllib; tomllib.loads(open('{f.path}').read())\"",
                        suggested_fix="Fix invalid TOML key/value or section table syntax.",
                        verification_method="Re-run TOML parse command and confirm exit code 0.",
                    )
                )

        elif suffix in {".yaml", ".yml"}:
            try:
                list(yaml.safe_load_all(text))
            except yaml.YAMLError as exc:
                lineno = None
                if hasattr(exc, "problem_mark") and exc.problem_mark is not None:
                    lineno = exc.problem_mark.line + 1
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-CONFIG-003", f.path, lineno, str(exc)[:60]),
                        rule_id="DIAG-CONFIG-003",
                        category="configuration",
                        severity=Severity.HIGH,
                        evidence_status="confirmed",
                        file_path=f.path,
                        line_number=lineno,
                        title=f"Invalid YAML syntax in {f.path}",
                        explanation=f"YAML parser raised an error: {exc}",
                        evidence=_get_line_snippet(text, lineno, context=1) or str(exc),
                        reproduction=f"python3 -c \"import yaml; list(yaml.safe_load_all(open('{f.path}')))\"",
                        suggested_fix="Fix indentation, colons, or quoting in the YAML document.",
                        verification_method="Parse file with `yaml.safe_load_all` and verify no exceptions occur.",
                    )
                )

        elif suffix in {".ini", ".cfg"} and Path(f.path).name in {"pytest.ini", "setup.cfg", "tox.ini"}:
            parser = configparser.ConfigParser()
            try:
                parser.read_string(text)
            except configparser.Error as exc:
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-CONFIG-004", f.path, 1, str(exc)[:60]),
                        rule_id="DIAG-CONFIG-004",
                        category="configuration",
                        severity=Severity.MEDIUM,
                        evidence_status="confirmed",
                        file_path=f.path,
                        line_number=1,
                        title=f"Invalid INI/CFG syntax in {f.path}",
                        explanation=f"ConfigParser failed: {exc}",
                        evidence=str(exc),
                        reproduction=f"python3 -c \"import configparser; c=configparser.ConfigParser(); c.read('{f.path}')\"",
                        suggested_fix="Ensure section headers `[section]` and `key = value` pairs are valid INI syntax.",
                        verification_method="Verify ConfigParser reads the file without errors.",
                    )
                )

    return findings


def _check_dependency_consistency(inventory: RepositoryInventory) -> list[DiagnosticFinding]:
    findings: list[DiagnosticFinding] = []
    # Check conflicting version specs for the same dependency across manifests
    by_pkg: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for dep in inventory.dependencies:
        norm = _normalize_pkg_name(dep.name)
        by_pkg[(dep.ecosystem, norm)].append((dep.source_file, dep.version_spec))

    for (eco, pkg), specs in by_pkg.items():
        distinct_specs = {s for _, s in specs if s and s != "*"}
        if len(distinct_specs) > 1:
            sources = ", ".join(f"{src} ({ver})" for src, ver in specs)
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_finding_id("DIAG-DEP-002", specs[0][0], 1, f"conflict:{eco}:{pkg}"),
                    rule_id="DIAG-DEP-002",
                    category="dependency",
                    severity=Severity.MEDIUM,
                    evidence_status="confirmed",
                    file_path=specs[0][0],
                    line_number=1,
                    title=f"Conflicting version constraints for `{pkg}` ({eco})",
                    explanation=f"Dependency `{pkg}` is declared with inconsistent constraints across manifests: {sources}.",
                    evidence=sources,
                    reproduction=f"Inspect dependency entries for `{pkg}` in {', '.join(sorted({s for s, _ in specs}))}.",
                    suggested_fix=f"Align `{pkg}` to a single consistent pinned version across all manifests.",
                    verification_method="Re-run PROJECT FORGE diagnostics and verify no version conflict remains.",
                )
            )

        # Unpinned production requirements.txt dependency
        for src, ver in specs:
            if eco == "python" and src.endswith("requirements.txt") and ver in {"", "*"}:
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-DEP-003", src, 1, f"unpinned:{pkg}"),
                        rule_id="DIAG-DEP-003",
                        category="dependency",
                        severity=Severity.LOW,
                        evidence_status="confirmed",
                        file_path=src,
                        line_number=1,
                        title=f"Unpinned production dependency `{pkg}` in {src}",
                        explanation=f"`{pkg}` in `{src}` has no version pin, which undermines reproducible builds.",
                        evidence=f"{src}: {pkg} (unpinned)",
                        reproduction=f"Inspect `{src}` for unpinned entry `{pkg}`.",
                        suggested_fix=f"Pin `{pkg}` to an explicit tested version (e.g., `{pkg}==<version>`).",
                        verification_method=f"Verify `{src}` pins `{pkg}` with `==` and re-run diagnostics.",
                    )
                )
    return findings


def _check_duplication_findings(inventory: RepositoryInventory) -> list[DiagnosticFinding]:
    findings: list[DiagnosticFinding] = []
    for block in inventory.duplicated_blocks:
        if len(block.occurrences) < 2:
            continue
        first = block.occurrences[0]
        locations = ", ".join(
            f"{o.file_path}:L{o.start_line}-L{o.end_line}" for o in block.occurrences
        )
        findings.append(
            DiagnosticFinding(
                finding_id=_make_finding_id(
                    "DIAG-DUP-001", first.file_path, first.start_line, block.fingerprint
                ),
                rule_id="DIAG-DUP-001",
                category="duplication",
                severity=Severity.MEDIUM if block.line_count >= 12 else Severity.LOW,
                evidence_status="confirmed",
                file_path=first.file_path,
                line_number=first.start_line,
                end_line=first.end_line,
                title=f"Duplicated code block ({block.line_count} normalized lines across {len(block.occurrences)} locations)",
                explanation=(
                    f"Identical logic block of {block.line_count} code lines is duplicated at: {locations}. "
                    "Code duplication increases bug propagation risk and maintenance overhead."
                ),
                evidence=block.snippet[:400],
                reproduction=f"Compare lines across {locations}.",
                suggested_fix="Extract the shared logic into a single reusable helper function or module and import it from each call site.",
                verification_method="Refactor duplicate blocks into a shared helper, re-run tests, and verify DIAG-DUP-001 clears.",
            )
        )
    return findings


def _resolve_relative_import(
    file_path: str, level: int, module: str | None, repo_file_set: set[str]
) -> bool:
    """Return True if a Python relative import resolves to a file/package in the repository."""
    parts = Path(file_path).parts[:-1]  # package directory segments
    if level - 1 > len(parts):
        return False
    base_parts = parts[: len(parts) - (level - 1)]
    if module:
        target_parts = list(base_parts) + module.split(".")
        cand_file = "/".join(target_parts) + ".py"
        cand_pkg = "/".join(target_parts) + "/__init__.py"
        return cand_file in repo_file_set or cand_pkg in repo_file_set
    # `from . import name` -> base directory exists
    return True


def _check_python_ast_diagnostics(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
    config: AnalysisConfig,
) -> tuple[list[DiagnosticFinding], dict[str, set[str]]]:
    """Run deep AST-based diagnostics on all Python files.

    Returns (findings, test_imported_modules_map) for coverage checks.
    """
    findings: list[DiagnosticFinding] = []
    local_tops, local_dotted = _collect_local_python_modules(inventory)
    declared_pkgs = _collect_declared_python_imports(inventory)
    stdlib_names = set(sys.stdlib_module_names) | {"__future__", "builtins", "typing_extensions"}
    repo_file_set = {f.path for f in inventory.files}
    has_python_manifest = any(d.ecosystem == "python" for d in inventory.dependencies)

    # First pass: parse ASTs and collect global function calls & test imports
    parsed_trees: dict[str, ast.Module] = {}
    all_called_names: set[str] = set()
    all_referenced_names: set[str] = set()
    test_imported_stems: set[str] = set()

    for f in inventory.files:
        if f.language != "Python" or f.is_binary:
            continue
        text = text_cache.get(f.path, "")
        try:
            tree = ast.parse(text, filename=f.path)
            parsed_trees[f.path] = tree
        except SyntaxError as exc:
            lineno = exc.lineno or 1
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_finding_id("DIAG-SYNTAX-001", f.path, lineno, str(exc.msg)),
                    rule_id="DIAG-SYNTAX-001",
                    category="syntax",
                    severity=Severity.CRITICAL,
                    evidence_status="confirmed",
                    file_path=f.path,
                    line_number=lineno,
                    title=f"Python SyntaxError in {f.path}",
                    explanation=f"Python AST parser failed at line {lineno}: {exc.msg}. This file cannot be imported or executed.",
                    evidence=_get_line_snippet(text, lineno, context=1) or (exc.text or "").strip(),
                    reproduction=f"python3 -m py_compile {f.path}",
                    suggested_fix="Fix the syntax error near the indicated line and ensure balanced delimiters, colons, and indentation.",
                    verification_method=f"Run `python3 -m py_compile {f.path}` and confirm exit code 0.",
                )
            )
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    all_called_names.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    all_called_names.add(node.func.attr)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                all_referenced_names.add(node.id)
            elif isinstance(node, ast.Attribute):
                all_referenced_names.add(node.attr)

        if f.is_test:
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for part in alias.name.split("."):
                            test_imported_stems.add(part)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    for part in node.module.split("."):
                        test_imported_stems.add(part)

    # Second pass: per-file deep diagnostics
    for f in inventory.files:
        if f.path not in parsed_trees:
            continue
        tree = parsed_trees[f.path]
        text = text_cache.get(f.path, "")
        is_init = Path(f.path).name == "__init__.py"

        # Collect names used within this file (for unused import detection)
        used_names_in_file: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                used_names_in_file.add(node.id)
            elif isinstance(node, ast.Attribute):
                # Base name is captured via Name; attribute captures attr
                pass
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Stringified type annotations like "MyModel"
                if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", node.value):
                    used_names_in_file.add(node.value)

        # Track imports inside TYPE_CHECKING or try/except ImportError
        guarded_import_lines: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                test_src = ast.unparse(node.test) if hasattr(ast, "unparse") else ""
                if "TYPE_CHECKING" in test_src:
                    for sub in ast.walk(node):
                        if isinstance(sub, (ast.Import, ast.ImportFrom)):
                            guarded_import_lines.add(sub.lineno)
            elif isinstance(node, ast.Try):
                for sub in node.body:
                    if isinstance(sub, (ast.Import, ast.ImportFrom)):
                        guarded_import_lines.add(sub.lineno)

        # 1. Import checks (broken imports, undeclared deps, unused imports)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_mod = alias.name.split(".")[0]
                    bound_name = (alias.asname or top_mod).split(".")[0]

                    if node.lineno not in guarded_import_lines:
                        _check_import_resolution(
                            findings=findings,
                            file_path=f.path,
                            lineno=node.lineno,
                            full_mod=alias.name,
                            top_mod=top_mod,
                            text=text,
                            stdlib_names=stdlib_names,
                            local_tops=local_tops,
                            local_dotted=local_dotted,
                            declared_pkgs=declared_pkgs,
                            has_python_manifest=has_python_manifest,
                            is_test=f.is_test,
                        )

                    if (
                        not is_init
                        and node.lineno not in guarded_import_lines
                        and bound_name not in used_names_in_file
                        and not bound_name.startswith("_")
                    ):
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id(
                                    "DIAG-DEAD-002", f.path, node.lineno, f"unused_import:{bound_name}"
                                ),
                                rule_id="DIAG-DEAD-002",
                                category="dead_code",
                                severity=Severity.LOW,
                                evidence_status="static_indicator",
                                file_path=f.path,
                                line_number=node.lineno,
                                title=f"Unused import `{alias.name}` in {f.path}",
                                explanation=f"Imported symbol `{bound_name}` is not referenced in `{f.path}`.",
                                evidence=_get_line_snippet(text, node.lineno),
                                reproduction=f"Inspect references to `{bound_name}` in `{f.path}`.",
                                suggested_fix=f"Remove unused import `{alias.name}` if it is not required for side effects.",
                                verification_method="Remove the import and run test suite to verify no NameError occurs.",
                            )
                        )

            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    # Relative import check
                    if not _resolve_relative_import(f.path, node.level, node.module, repo_file_set):
                        target_desc = "." * node.level + (node.module or "")
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id(
                                    "DIAG-IMPORT-001", f.path, node.lineno, f"rel:{target_desc}"
                                ),
                                rule_id="DIAG-IMPORT-001",
                                category="broken_import",
                                severity=Severity.HIGH,
                                evidence_status="confirmed",
                                file_path=f.path,
                                line_number=node.lineno,
                                title=f"Broken relative import `{target_desc}` in {f.path}",
                                explanation=f"Relative import `{target_desc}` does not resolve to any Python module or package in the repository.",
                                evidence=_get_line_snippet(text, node.lineno),
                                reproduction=f"python3 -c \"import importlib.util; ...\" or import `{f.path}`",
                                suggested_fix=f"Verify the module path for `{target_desc}` or create the missing module.",
                                verification_method="Import the module in Python and confirm no ImportError or ModuleNotFoundError is raised.",
                            )
                        )
                elif node.module and node.lineno not in guarded_import_lines:
                    top_mod = node.module.split(".")[0]
                    _check_import_resolution(
                        findings=findings,
                        file_path=f.path,
                        lineno=node.lineno,
                        full_mod=node.module,
                        top_mod=top_mod,
                        text=text,
                        stdlib_names=stdlib_names,
                        local_tops=local_tops,
                        local_dotted=local_dotted,
                        declared_pkgs=declared_pkgs,
                        has_python_manifest=has_python_manifest,
                        is_test=f.is_test,
                    )

                # Check unused imported symbols from `from x import y`
                if (
                    not is_init
                    and node.module != "__future__"
                    and node.lineno not in guarded_import_lines
                ):
                    for alias in node.names:
                        if alias.name == "*":
                            continue
                        bound_name = alias.asname or alias.name
                        if bound_name not in used_names_in_file and not bound_name.startswith("_"):
                            findings.append(
                                DiagnosticFinding(
                                    finding_id=_make_finding_id(
                                        "DIAG-DEAD-002", f.path, node.lineno, f"unused_from:{bound_name}"
                                    ),
                                    rule_id="DIAG-DEAD-002",
                                    category="dead_code",
                                    severity=Severity.LOW,
                                    evidence_status="static_indicator",
                                    file_path=f.path,
                                    line_number=node.lineno,
                                    title=f"Unused imported symbol `{bound_name}` in {f.path}",
                                    explanation=f"Symbol `{bound_name}` imported from `{node.module or '.'}` is never referenced in `{f.path}`.",
                                    evidence=_get_line_snippet(text, node.lineno),
                                    reproduction=f"Search `{f.path}` for usages of `{bound_name}`.",
                                    suggested_fix=f"Remove `{bound_name}` from the import statement.",
                                    verification_method="Remove unused symbol and run tests to verify clean execution.",
                                )
                            )

        # 2. Function-level checks (maintainability, mutable defaults, unreachable code, unused funcs, error handling, perf)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_lines = (node.end_lineno or node.lineno) - node.lineno + 1
                complexity = _compute_cyclomatic_complexity(node)

                # Mutable default arguments
                for default in list(node.args.defaults) + [
                    d for d in node.args.kw_defaults if d is not None
                ]:
                    if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id(
                                    "DIAG-RUNTIME-001", f.path, node.lineno, f"mutdef:{node.name}"
                                ),
                                rule_id="DIAG-RUNTIME-001",
                                category="runtime_risk",
                                severity=Severity.MEDIUM,
                                evidence_status="confirmed",
                                file_path=f.path,
                                line_number=node.lineno,
                                title=f"Mutable default argument in `{node.name}()`",
                                explanation=(
                                    f"Function `{node.name}` uses a mutable literal (`list`, `dict`, or `set`) as a default parameter. "
                                    "Python evaluates default values once at function definition time, causing state to leak across calls."
                                ),
                                evidence=_get_line_snippet(text, node.lineno),
                                reproduction=f"Call `{node.name}()` twice while mutating the default parameter and observe shared state.",
                                suggested_fix="Use `None` as the default value and initialize the mutable container inside the function body.",
                                verification_method="Update default to `None` and add a unit test invoking the function repeatedly.",
                            )
                        )
                        break

                # High cyclomatic complexity
                if complexity > config.max_cyclomatic_complexity and not f.is_test:
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_finding_id(
                                "DIAG-MAINT-001", f.path, node.lineno, f"complexity:{node.name}"
                            ),
                            rule_id="DIAG-MAINT-001",
                            category="maintainability",
                            severity=Severity.MEDIUM if complexity <= 18 else Severity.HIGH,
                            evidence_status="static_indicator",
                            file_path=f.path,
                            line_number=node.lineno,
                            end_line=node.end_lineno,
                            title=f"High cyclomatic complexity ({complexity}) in `{node.name}()`",
                            explanation=(
                                f"`{node.name}` has cyclomatic complexity {complexity} (threshold: {config.max_cyclomatic_complexity}). "
                                "High branching complexity increases defect density and testing difficulty."
                            ),
                            evidence=_get_line_snippet(text, node.lineno),
                            reproduction=f"Review branching paths inside `{node.name}` at {f.path}:L{node.lineno}.",
                            suggested_fix="Decompose complex branches into smaller single-responsibility helper functions or lookup tables.",
                            verification_method="Refactor function and confirm cyclomatic complexity drops below configured threshold.",
                        )
                    )

                # Long function
                if func_lines > config.max_function_lines and not f.is_test:
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_finding_id(
                                "DIAG-MAINT-002", f.path, node.lineno, f"length:{node.name}"
                            ),
                            rule_id="DIAG-MAINT-002",
                            category="maintainability",
                            severity=Severity.LOW,
                            evidence_status="static_indicator",
                            file_path=f.path,
                            line_number=node.lineno,
                            end_line=node.end_lineno,
                            title=f"Long function `{node.name}()` ({func_lines} lines)",
                            explanation=(
                                f"`{node.name}` spans {func_lines} lines (threshold: {config.max_function_lines}), "
                                "reducing readability and ease of unit testing."
                            ),
                            evidence=_get_line_snippet(text, node.lineno),
                            reproduction=f"Inspect `{f.path}` lines {node.lineno}-{node.end_lineno}.",
                            suggested_fix="Split cohesive sub-steps into well-named helper functions.",
                            verification_method="Verify function line count is within threshold and tests pass.",
                        )
                    )

            # Unreachable statements after return/raise/break/continue
            if hasattr(node, "body") and isinstance(getattr(node, "body"), list):
                body_stmts = getattr(node, "body")
                for idx, stmt in enumerate(body_stmts[:-1]):
                    if isinstance(stmt, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                        dead_stmt = body_stmts[idx + 1]
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id(
                                    "DIAG-DEAD-001", f.path, dead_stmt.lineno, "unreachable"
                                ),
                                rule_id="DIAG-DEAD-001",
                                category="dead_code",
                                severity=Severity.MEDIUM,
                                evidence_status="confirmed",
                                file_path=f.path,
                                line_number=dead_stmt.lineno,
                                title=f"Unreachable code after `{type(stmt).__name__.lower()}` in {f.path}",
                                explanation=(
                                    f"Statement at line {dead_stmt.lineno} immediately follows a terminating "
                                    f"`{type(stmt).__name__.lower()}` statement at line {stmt.lineno} and can never execute."
                                ),
                                evidence=_get_line_snippet(text, dead_stmt.lineno, context=1),
                                reproduction=f"Inspect control flow at {f.path}:L{stmt.lineno}-L{dead_stmt.lineno}.",
                                suggested_fix="Remove the unreachable code or restructure the conditional control flow.",
                                verification_method="Re-run diagnostics and verify DIAG-DEAD-001 is resolved.",
                            )
                        )
                        break

            # Literal division by zero
            if isinstance(node, ast.BinOp) and isinstance(
                node.op, (ast.Div, ast.FloorDiv, ast.Mod)
            ):
                if isinstance(node.right, ast.Constant) and node.right.value == 0:
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_finding_id("DIAG-RUNTIME-002", f.path, node.lineno, "divzero"),
                            rule_id="DIAG-RUNTIME-002",
                            category="runtime_risk",
                            severity=Severity.HIGH,
                            evidence_status="confirmed",
                            file_path=f.path,
                            line_number=node.lineno,
                            title=f"Literal division by zero in {f.path}",
                            explanation="Division or modulo by literal `0` will unconditionally raise `ZeroDivisionError` at runtime.",
                            evidence=_get_line_snippet(text, node.lineno),
                            reproduction=f"Execute the code path reaching {f.path}:L{node.lineno}.",
                            suggested_fix="Replace the zero divisor with a valid non-zero value or guard against zero denominators.",
                            verification_method="Run unit test exercising this code path and verify no ZeroDivisionError occurs.",
                        )
                    )

            # Error handling: bare except or swallowed Exception: pass
            if isinstance(node, ast.ExceptHandler):
                if node.type is None:
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_finding_id("DIAG-ERR-001", f.path, node.lineno, "bare_except"),
                            rule_id="DIAG-ERR-001",
                            category="error_handling",
                            severity=Severity.MEDIUM,
                            evidence_status="confirmed",
                            file_path=f.path,
                            line_number=node.lineno,
                            title=f"Bare `except:` clause in {f.path}",
                            explanation="Bare `except:` catches `SystemExit`, `KeyboardInterrupt`, and hides unexpected programming errors.",
                            evidence=_get_line_snippet(text, node.lineno, context=1),
                            reproduction=f"Inspect exception handler at {f.path}:L{node.lineno}.",
                            suggested_fix="Catch specific exception types (e.g., `except ValueError as exc:`) and log or handle explicitly.",
                            verification_method="Update exception handler and confirm tests and diagnostics pass.",
                        )
                    )
                elif len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    exc_name = ast.unparse(node.type) if hasattr(ast, "unparse") else "Exception"
                    if "Exception" in exc_name or "BaseException" in exc_name:
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id("DIAG-ERR-002", f.path, node.lineno, "swallowed_exc"),
                                rule_id="DIAG-ERR-002",
                                category="error_handling",
                                severity=Severity.MEDIUM,
                                evidence_status="static_indicator",
                                file_path=f.path,
                                line_number=node.lineno,
                                title=f"Broad exception silently swallowed (`{exc_name}: pass`) in {f.path}",
                                explanation="Catching broad exceptions and doing `pass` silently masks runtime failures and complicates debugging.",
                                evidence=_get_line_snippet(text, node.lineno, context=1),
                                reproduction=f"Inspect exception handler at {f.path}:L{node.lineno}.",
                                suggested_fix="Log the exception with context, narrow the caught exception type, or re-raise if unrecoverable.",
                                verification_method="Verify failure paths log or surface errors as intended.",
                            )
                        )

        # 3. Potentially unused top-level functions (non-test, non-decorated, non-dunder)
        if not f.is_test:
            for stmt in tree.body:
                if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if (
                        stmt.decorator_list
                        or stmt.name.startswith("__")
                        or stmt.name in {"main", "create_app", "app"}
                    ):
                        continue
                    if stmt.name not in all_called_names and stmt.name not in all_referenced_names:
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id(
                                    "DIAG-DEAD-003", f.path, stmt.lineno, f"unused_func:{stmt.name}"
                                ),
                                rule_id="DIAG-DEAD-003",
                                category="dead_code",
                                severity=Severity.LOW,
                                evidence_status="static_indicator",
                                file_path=f.path,
                                line_number=stmt.lineno,
                                title=f"Potentially unused function `{stmt.name}()` in {f.path}",
                                explanation=(
                                    f"Top-level function `{stmt.name}` has no static call sites or references across inspected Python files. "
                                    "(Note: dynamic dispatch or external callers cannot be ruled out statically.)"
                                ),
                                evidence=_get_line_snippet(text, stmt.lineno),
                                reproduction=f"Search repository for references to `{stmt.name}`.",
                                suggested_fix=f"Remove `{stmt.name}` if obsolete, or add unit tests / document it if it is part of a public API.",
                                verification_method="Verify no external callers depend on it, remove or test, and re-run test suite.",
                            )
                        )

        # 4. Performance bottlenecks & unclosed open() & unprotected I/O
        if not f.is_test:
            _check_perf_and_io_patterns(tree, f.path, text, findings)

    return findings, {"test_imported_stems": test_imported_stems}


def _check_import_resolution(
    findings: list[DiagnosticFinding],
    file_path: str,
    lineno: int,
    full_mod: str,
    top_mod: str,
    text: str,
    stdlib_names: set[str],
    local_tops: set[str],
    local_dotted: set[str],
    declared_pkgs: set[str],
    has_python_manifest: bool,
    is_test: bool,
) -> None:
    if top_mod in stdlib_names:
        return
    if top_mod in local_tops or full_mod in local_dotted:
        # Check if a local submodule import targets a non-existent submodule
        if top_mod in local_tops and "." in full_mod and full_mod not in local_dotted:
            # Could be importing a symbol from a module; check parent module exists
            parent = ".".join(full_mod.split(".")[:-1])
            if parent not in local_dotted:
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id(
                            "DIAG-IMPORT-001", file_path, lineno, f"local_missing:{full_mod}"
                        ),
                        rule_id="DIAG-IMPORT-001",
                        category="broken_import",
                        severity=Severity.HIGH,
                        evidence_status="confirmed",
                        file_path=file_path,
                        line_number=lineno,
                        title=f"Broken local module import `{full_mod}` in {file_path}",
                        explanation=f"Local package `{top_mod}` exists in the repository, but submodule `{full_mod}` was not found.",
                        evidence=_get_line_snippet(text, lineno),
                        reproduction=f"python3 -c \"import {full_mod}\"",
                        suggested_fix=f"Fix the module path `{full_mod}` or add the missing submodule file.",
                        verification_method=f"Run `python3 -c \"import {full_mod}\"` with repository on PYTHONPATH.",
                    )
                )
        return

    norm_top = _normalize_pkg_name(top_mod)
    is_declared = norm_top in declared_pkgs or top_mod.lower() in declared_pkgs
    try:
        spec = importlib.util.find_spec(top_mod)
        is_installed = spec is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        is_installed = False

    if not is_installed and not is_declared:
        findings.append(
            DiagnosticFinding(
                finding_id=_make_finding_id(
                    "DIAG-IMPORT-001", file_path, lineno, f"unresolved:{full_mod}"
                ),
                rule_id="DIAG-IMPORT-001",
                category="broken_import",
                severity=Severity.HIGH,
                evidence_status="confirmed",
                file_path=file_path,
                line_number=lineno,
                title=f"Unresolved import `{full_mod}` in {file_path}",
                explanation=(
                    f"Module `{top_mod}` is not part of Python stdlib, not found in the repository, "
                    "not declared in dependency manifests, and not installed in the active Python environment."
                ),
                evidence=_get_line_snippet(text, lineno),
                reproduction=f"python3 -c \"import {top_mod}\"",
                suggested_fix=(
                    f"Fix the misspelled module name or add `{top_mod}` to `requirements.txt` / `pyproject.toml` and install it."
                ),
                verification_method=f"Install or correct `{top_mod}` and confirm `python3 -c \"import {top_mod}\"` succeeds.",
            )
        )
    elif is_installed and not is_declared and has_python_manifest and not is_test:
        findings.append(
            DiagnosticFinding(
                finding_id=_make_finding_id(
                    "DIAG-DEP-001", file_path, lineno, f"undeclared:{top_mod}"
                ),
                rule_id="DIAG-DEP-001",
                category="dependency",
                severity=Severity.MEDIUM,
                evidence_status="confirmed",
                file_path=file_path,
                line_number=lineno,
                title=f"Undeclared third-party dependency `{top_mod}` imported in {file_path}",
                explanation=(
                    f"`{top_mod}` is imported in source code and happens to be present in the current environment, "
                    "but is missing from `requirements.txt` and `pyproject.toml`."
                ),
                evidence=_get_line_snippet(text, lineno),
                reproduction=f"Install the project in a fresh virtual environment from its manifests and import `{file_path}`.",
                suggested_fix=f"Declare a pinned version of `{top_mod}` in `requirements.txt` or `pyproject.toml`.",
                verification_method="Add the dependency to manifests and verify a clean venv installation imports cleanly.",
            )
        )
    elif not is_installed and is_declared:
        findings.append(
            DiagnosticFinding(
                finding_id=_make_finding_id(
                    "DIAG-DEP-004", file_path, lineno, f"not_installed:{top_mod}"
                ),
                rule_id="DIAG-DEP-004",
                category="dependency",
                severity=Severity.MEDIUM,
                evidence_status="confirmed",
                file_path=file_path,
                line_number=lineno,
                title=f"Declared dependency `{top_mod}` is not installed in active environment",
                explanation=(
                    f"`{top_mod}` is declared in project manifests and imported by `{file_path}`, "
                    "but is not installed in the current Python runtime."
                ),
                evidence=_get_line_snippet(text, lineno),
                reproduction=f"python3 -c \"import {top_mod}\"",
                suggested_fix="Install project dependencies (`pip install -r requirements.txt` or `pip install -e .`).",
                verification_method=f"Run `python3 -c \"import {top_mod}\"` after installing dependencies.",
            )
        )


def _check_perf_and_io_patterns(
    tree: ast.Module,
    file_path: str,
    text: str,
    findings: list[DiagnosticFinding],
) -> None:
    """Detect nested-loop bottlenecks, regex compile in loops, loop string concat, and unclosed open()."""
    # Map parent nodes to detect `with open(...)` and `try` blocks
    parent_map: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[child] = parent

    def _inside_try(node: ast.AST) -> bool:
        cur = parent_map.get(node)
        while cur is not None:
            if isinstance(cur, ast.Try):
                return True
            cur = parent_map.get(cur)
        return False

    def _inside_with(node: ast.AST) -> bool:
        cur = parent_map.get(node)
        while cur is not None:
            if isinstance(cur, (ast.With, ast.AsyncWith, ast.withitem)):
                return True
            if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
                return False
            cur = parent_map.get(cur)
        return False

    def _loop_depth(node: ast.AST) -> int:
        depth = 0
        cur = parent_map.get(node)
        while cur is not None:
            if isinstance(cur, (ast.For, ast.AsyncFor, ast.While)):
                depth += 1
            cur = parent_map.get(cur)
        return depth

    reported_perf_lines: set[int] = set()
    reported_unprotected_funcs: set[int] = set()

    for node in ast.walk(tree):
        # Deeply nested loops (depth >= 2 means 3 nested loops including self)
        if isinstance(node, (ast.For, ast.AsyncFor, ast.While)):
            depth = _loop_depth(node)
            if depth >= 2 and node.lineno not in reported_perf_lines:
                reported_perf_lines.add(node.lineno)
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-PERF-001", file_path, node.lineno, "nested_loops"),
                        rule_id="DIAG-PERF-001",
                        category="performance",
                        severity=Severity.MEDIUM,
                        evidence_status="static_indicator",
                        file_path=file_path,
                        line_number=node.lineno,
                        title=f"Deeply nested loop (depth {depth + 1}) in {file_path}",
                        explanation=(
                            f"Loop at line {node.lineno} is nested {depth + 1} levels deep, indicating potential "
                            "O(n^3) or higher algorithmic complexity on large inputs."
                        ),
                        evidence=_get_line_snippet(text, node.lineno, context=1),
                        reproduction=f"Benchmark `{file_path}` around line {node.lineno} with progressively larger inputs.",
                        suggested_fix="Index inner collections with a `dict` or `set` to reduce lookup complexity to O(1).",
                        verification_method="Profile execution time before and after refactoring with representative dataset sizes.",
                    )
                )

        # Regex compilation inside a loop
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if (
                isinstance(node.func.value, ast.Name)
                and node.func.value.id == "re"
                and node.func.attr == "compile"
                and _loop_depth(node) >= 1
            ):
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-PERF-002", file_path, node.lineno, "re_compile_loop"),
                        rule_id="DIAG-PERF-002",
                        category="performance",
                        severity=Severity.LOW,
                        evidence_status="static_indicator",
                        file_path=file_path,
                        line_number=node.lineno,
                        title=f"`re.compile()` invoked inside a loop in {file_path}",
                        explanation="Compiling regular expressions repeatedly inside a loop wastes CPU cycles.",
                        evidence=_get_line_snippet(text, node.lineno),
                        reproduction=f"Inspect loop containing `re.compile` at {file_path}:L{node.lineno}.",
                        suggested_fix="Hoist `re.compile(...)` to module level or outside the loop.",
                        verification_method="Confirm pattern is compiled once outside the loop and tests pass.",
                    )
                )

        # String concatenation with += inside a loop
        if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add) and _loop_depth(node) >= 1:
            if isinstance(node.value, (ast.JoinedStr, ast.Constant)) and (
                isinstance(node.value, ast.JoinedStr) or isinstance(node.value.value, str)
            ):
                if node.lineno not in reported_perf_lines:
                    reported_perf_lines.add(node.lineno)
                    findings.append(
                        DiagnosticFinding(
                            finding_id=_make_finding_id("DIAG-PERF-003", file_path, node.lineno, "str_concat_loop"),
                            rule_id="DIAG-PERF-003",
                            category="performance",
                            severity=Severity.LOW,
                            evidence_status="static_indicator",
                            file_path=file_path,
                            line_number=node.lineno,
                            title=f"String concatenation (`+=`) inside loop in {file_path}",
                            explanation="Repeated string concatenation inside a loop allocates intermediate string objects on every iteration.",
                            evidence=_get_line_snippet(text, node.lineno),
                            reproduction=f"Inspect loop string accumulation at {file_path}:L{node.lineno}.",
                            suggested_fix="Accumulate fragments in a `list` and combine them once with `''.join(parts)`.",
                            verification_method="Refactor to `list.append` + `join` and verify identical output via tests.",
                        )
                    )

        # Unclosed open() outside with context manager
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            if not _inside_with(node):
                findings.append(
                    DiagnosticFinding(
                        finding_id=_make_finding_id("DIAG-RUNTIME-003", file_path, node.lineno, "unclosed_open"),
                        rule_id="DIAG-RUNTIME-003",
                        category="runtime_risk",
                        severity=Severity.LOW,
                        evidence_status="static_indicator",
                        file_path=file_path,
                        line_number=node.lineno,
                        title=f"`open()` called outside a `with` context manager in {file_path}",
                        explanation="Opening file handles without `with` risks leaking file descriptors if an exception occurs before `.close()`.",
                        evidence=_get_line_snippet(text, node.lineno),
                        reproduction=f"Inspect file handle usage at {file_path}:L{node.lineno}.",
                        suggested_fix="Wrap `open(...)` in a `with open(...) as handle:` block.",
                        verification_method="Confirm file handle uses context manager and passes tests under `python -W default`.",
                    )
                )

        # Unprotected external I/O (requests / urllib / json.loads) outside try/except
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            call_full = ""
            if isinstance(node.func.value, ast.Name):
                call_full = f"{node.func.value.id}.{node.func.attr}"
            if call_full in {"requests.get", "requests.post", "requests.put", "requests.delete", "urllib.urlopen"}:
                if not _inside_try(node):
                    # Group by enclosing function so we emit at most once per function
                    enclosing_line = node.lineno
                    cur = parent_map.get(node)
                    while cur is not None:
                        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            enclosing_line = cur.lineno
                            break
                        cur = parent_map.get(cur)
                    if enclosing_line not in reported_unprotected_funcs:
                        reported_unprotected_funcs.add(enclosing_line)
                        findings.append(
                            DiagnosticFinding(
                                finding_id=_make_finding_id("DIAG-ERR-003", file_path, node.lineno, call_full),
                                rule_id="DIAG-ERR-003",
                                category="error_handling",
                                severity=Severity.LOW,
                                evidence_status="static_indicator",
                                file_path=file_path,
                                line_number=node.lineno,
                                title=f"Unprotected network call `{call_full}()` without error handling",
                                explanation=f"`{call_full}()` can raise timeout or connection errors; no surrounding `try/except` block was detected.",
                                evidence=_get_line_snippet(text, node.lineno),
                                reproduction=f"Simulate network outage when invoking `{file_path}` at line {node.lineno}.",
                                suggested_fix="Add explicit timeout parameter and handle connection/timeout exceptions cleanly.",
                                verification_method="Add a mocked failure unit test confirming graceful error handling.",
                            )
                        )


def _check_test_coverage_gaps(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
    test_imported_stems: set[str],
) -> list[DiagnosticFinding]:
    findings: list[DiagnosticFinding] = []
    test_filenames = {Path(f.path).stem.lower() for f in inventory.files if f.is_test}

    for f in inventory.files:
        if f.language != "Python" or f.is_test or f.is_binary:
            continue
        p = Path(f.path)
        if p.name in {"__init__.py", "__main__.py", "conftest.py", "setup.py"}:
            continue
        if f.lines < 15:
            continue

        stem = p.stem
        has_named_test = (
            f"test_{stem.lower()}" in test_filenames
            or f"{stem.lower()}_test" in test_filenames
            or stem in test_imported_stems
        )
        if not has_named_test:
            # Verify module actually defines functions or classes (not pure constants/config)
            text = text_cache.get(f.path, "")
            try:
                tree = ast.parse(text)
            except SyntaxError:
                continue
            defs = [
                n.name
                for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            ]
            if not defs:
                continue
            findings.append(
                DiagnosticFinding(
                    finding_id=_make_finding_id("DIAG-TESTCOV-001", f.path, 1, stem),
                    rule_id="DIAG-TESTCOV-001",
                    category="test_coverage",
                    severity=Severity.LOW,
                    evidence_status="static_indicator",
                    file_path=f.path,
                    line_number=1,
                    title=f"No direct test module detected for `{f.path}`",
                    explanation=(
                        f"Source module `{f.path}` defines {len(defs)} top-level symbol(s) "
                        f"({', '.join(defs[:5])}) but has no matching `test_{stem}.py` and is not directly imported by any discovered test file."
                    ),
                    evidence=f"Defined symbols: {', '.join(defs[:8])}",
                    reproduction="Search test files for imports referencing this module.",
                    suggested_fix=f"Create `tests/test_{stem}.py` covering happy paths and edge cases for {', '.join(defs[:3])}.",
                    verification_method=f"Run `pytest tests/test_{stem}.py` and verify all new tests pass.",
                )
            )
    return findings


def run_code_diagnostics(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
    config: AnalysisConfig,
) -> list[DiagnosticFinding]:
    """Execute MODULE B Automated Code Diagnostics (Python + JS/TS + Go + Configs) and return sorted findings."""
    from forge.analyzers.go_diagnostics import run_go_diagnostics
    from forge.analyzers.js_diagnostics import run_js_ts_diagnostics

    findings: list[DiagnosticFinding] = []

    findings.extend(_check_config_files(inventory, text_cache))
    findings.extend(_check_dependency_consistency(inventory))
    findings.extend(_check_duplication_findings(inventory))
    ast_findings, cov_info = _check_python_ast_diagnostics(inventory, text_cache, config)
    findings.extend(ast_findings)
    findings.extend(run_js_ts_diagnostics(inventory, text_cache))
    findings.extend(run_go_diagnostics(inventory, text_cache))
    findings.extend(
        _check_test_coverage_gaps(inventory, text_cache, cov_info["test_imported_stems"])
    )

    findings.sort(
        key=lambda f: (
            SEVERITY_ORDER.get(f.severity.value, 99),
            f.file_path,
            f.line_number or 0,
            f.rule_id,
        )
    )
    logger.info("Code diagnostics complete: %d findings", len(findings))
    return findings
