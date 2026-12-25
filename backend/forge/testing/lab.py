"""MODULE C — Automated Testing Laboratory.

Safely discovers tests across supported ecosystems (Python pytest/unittest, JS/TS
vitest/jest/node, Go, Rust), generates missing-test recommendations, and executes
tests inside controlled subprocesses with strict timeouts ONLY when explicitly
permitted by the user.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from forge.config import AnalysisConfig
from forge.logging_config import get_logger
from forge.models import (
    MissingTestRecommendation,
    RepositoryInventory,
    TestCaseResult,
    TestLabResult,
)

logger = get_logger("testing.lab")

UNTRUSTED_EXECUTION_WARNING = (
    "WARNING: Executing a repository's test suite runs arbitrary code from that repository. "
    "Tests are executed in a controlled subprocess with a timeout, but you must explicitly confirm "
    "that you trust this repository before PROJECT FORGE will run its tests."
)


def _count_python_tests_in_file(text: str) -> int:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return len(re.findall(r"^\s*(?:async\s+)?def\s+test_", text, re.M))
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            count += 1
    return count


def _count_js_tests_in_file(text: str) -> int:
    return len(re.findall(r"\b(?:it|test)\s*\(", text))


def _generate_missing_test_recommendations(
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
) -> list[MissingTestRecommendation]:
    recs: list[MissingTestRecommendation] = []
    test_files = [f for f in inventory.files if f.is_test]
    test_stems = {Path(f.path).stem.lower() for f in test_files}

    imported_by_tests: set[str] = set()
    for tf in test_files:
        content = text_cache.get(tf.path, "")
        for m in re.finditer(r"(?:from|import)\s+([A-Za-z0-9_.]+)", content):
            for part in m.group(1).split("."):
                imported_by_tests.add(part)

    for f in inventory.files:
        if f.language != "Python" or f.is_test or f.is_binary:
            continue
        p = Path(f.path)
        if p.name in {"__init__.py", "__main__.py", "conftest.py", "setup.py"}:
            continue
        text = text_cache.get(f.path, "")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            recs.append(
                MissingTestRecommendation(
                    source_file=f.path,
                    reason="File currently has a SyntaxError; fix syntax first, then add unit tests.",
                    suggested_test_file=f"tests/test_{p.stem}.py",
                    untested_symbols=[],
                )
            )
            continue

        symbols = [
            n.name
            for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and not n.name.startswith("_")
        ]
        if not symbols:
            continue

        stem = p.stem
        is_tested = (
            f"test_{stem.lower()}" in test_stems
            or f"{stem.lower()}_test" in test_stems
            or stem in imported_by_tests
        )
        if not is_tested:
            recs.append(
                MissingTestRecommendation(
                    source_file=f.path,
                    reason=f"Module defines {len(symbols)} public symbol(s) with no matching test file or test import.",
                    suggested_test_file=f"tests/test_{stem}.py",
                    untested_symbols=symbols[:10],
                )
            )
        else:
            # Check if specific public functions in a partially-tested module are never mentioned in tests
            all_test_text = "\n".join(text_cache.get(tf.path, "") for tf in test_files)
            unmentioned = [
                sym for sym in symbols if not re.search(rf"\b{re.escape(sym)}\b", all_test_text)
            ]
            if unmentioned:
                recs.append(
                    MissingTestRecommendation(
                        source_file=f.path,
                        reason=f"{len(unmentioned)} public symbol(s) in `{f.path}` are not referenced by existing tests.",
                        suggested_test_file=f"tests/test_{stem}.py",
                        untested_symbols=unmentioned[:10],
                    )
                )

    return recs


def discover_tests(
    inventory: RepositoryInventory, text_cache: dict[str, str]
) -> TestLabResult:
    """Safely discover test suites and missing-test recommendations without executing code."""
    discovered_frameworks: list[str] = []
    test_files: list[str] = []
    discovered_count = 0

    py_tests = [f for f in inventory.files if f.is_test and f.language == "Python"]
    js_tests = [
        f for f in inventory.files if f.is_test and f.language in {"TypeScript", "JavaScript"}
    ]
    go_tests = [f for f in inventory.files if f.is_test and f.language == "Go"]
    rust_files = [
        f
        for f in inventory.files
        if f.language == "Rust" and (f.is_test or "#[test]" in text_cache.get(f.path, ""))
    ]

    if py_tests:
        uses_pytest = any(
            "pytest" in text_cache.get(f.path, "") for f in py_tests
        ) or any(d.name.lower() == "pytest" for d in inventory.dependencies) or any(
            Path(f.path).name in {"pytest.ini", "conftest.py"} for f in inventory.files
        )
        discovered_frameworks.append("pytest" if uses_pytest else "pytest/unittest")
        for f in py_tests:
            test_files.append(f.path)
            discovered_count += max(1, _count_python_tests_in_file(text_cache.get(f.path, "")))

    if js_tests:
        dep_names = {d.name.lower() for d in inventory.dependencies if d.ecosystem == "npm"}
        if "vitest" in dep_names:
            discovered_frameworks.append("vitest")
        elif "jest" in dep_names:
            discovered_frameworks.append("jest")
        else:
            discovered_frameworks.append("node:test")
        for f in js_tests:
            test_files.append(f.path)
            discovered_count += max(1, _count_js_tests_in_file(text_cache.get(f.path, "")))

    if go_tests:
        discovered_frameworks.append("go test")
        for f in go_tests:
            test_files.append(f.path)
            discovered_count += len(
                re.findall(r"^func\s+Test[A-Z0-9_]*\s*\(", text_cache.get(f.path, ""), re.M)
            )

    if rust_files:
        discovered_frameworks.append("cargo test")
        for f in rust_files:
            test_files.append(f.path)
            discovered_count += max(
                1, len(re.findall(r"#\[(?:tokio::)?test\]", text_cache.get(f.path, "")))
            )

    recs = _generate_missing_test_recommendations(inventory, text_cache)

    return TestLabResult(
        discovered_frameworks=discovered_frameworks,
        discovered_test_files=sorted(test_files),
        discovered_test_count=discovered_count,
        execution_permitted=False,
        executed=False,
        execution_warning=UNTRUSTED_EXECUTION_WARNING,
        missing_test_recommendations=recs,
    )


def _categorize_failure(message: str, traceback_text: str) -> str:
    combined = f"{message}\n{traceback_text}"
    if "TimeoutExpired" in combined or "timed out" in combined.lower():
        return "timeout"
    if "SyntaxError" in combined or "IndentationError" in combined:
        return "syntax_error"
    if "ModuleNotFoundError" in combined or "ImportError" in combined:
        return "import_error"
    if "ERROR collecting" in combined or "collection failure" in combined.lower():
        return "collection_error"
    if any(
        err in message or f"E   {err}" in traceback_text
        for err in ("TypeError", "ValueError", "AttributeError", "KeyError", "IndexError", "ZeroDivisionError")
    ):
        return "type_or_value_error"
    if (
        "AssertionError" in combined
        or "assertion failed" in combined.lower()
        or "assertion `" in combined.lower()
        or message.lstrip().startswith("assert ")
        or "E   assert " in traceback_text
    ):
        return "assertion_failure"
    if any(
        err in combined
        for err in ("TypeError", "ValueError", "AttributeError", "KeyError", "IndexError", "ZeroDivisionError")
    ):
        return "type_or_value_error"
    return "runtime_exception"


def _parse_junit_xml(xml_path: Path, repo_root: Path | None = None) -> list[TestCaseResult]:
    cases: list[TestCaseResult] = []
    if not xml_path.exists():
        return cases
    try:
        tree = ET.parse(xml_path)
    except ET.ParseError:
        return cases

    root = tree.getroot()
    for tc in root.iter("testcase"):
        classname = tc.attrib.get("classname", "")
        name = tc.attrib.get("name", "")
        file_attr = tc.attrib.get("file", "")
        duration_sec = float(tc.attrib.get("time", "0") or 0.0)

        # Construct pytest-compatible node_id relative to repo_root
        class_suffix = ""
        if file_attr:
            file_path = file_attr.replace("\\", "/")
        elif classname:
            parts = classname.split(".")
            if parts and parts[-1] and parts[-1][0].isupper() and len(parts) >= 2:
                file_path = "/".join(parts[:-1]) + ".py"
                class_suffix = f"::{parts[-1]}"
            else:
                file_path = "/".join(parts) + ".py"
        else:
            file_path = ""

        # Strip parent directory prefix if pytest resolved rootdir above repo_root
        if repo_root is not None and file_path:
            if not (repo_root / file_path).exists():
                prefix = f"{repo_root.name}/"
                if file_path.startswith(prefix) and (repo_root / file_path[len(prefix) :]).exists():
                    file_path = file_path[len(prefix) :]

        node_id = f"{file_path}{class_suffix}::{name}" if file_path else name

        failure_el = tc.find("failure")
        error_el = tc.find("error")
        skipped_el = tc.find("skipped")

        if failure_el is not None:
            msg = failure_el.attrib.get("message", "")
            tb = (failure_el.text or "").strip()
            cases.append(
                TestCaseResult(
                    node_id=node_id,
                    name=name,
                    file_path=file_path,
                    status="failed",
                    duration_ms=round(duration_sec * 1000.0, 2),
                    failure_category=_categorize_failure(msg, tb),
                    message=msg[:500],
                    traceback=tb[:3000],
                )
            )
        elif error_el is not None:
            msg = error_el.attrib.get("message", "")
            tb = (error_el.text or "").strip()
            cases.append(
                TestCaseResult(
                    node_id=node_id,
                    name=name,
                    file_path=file_path,
                    status="error",
                    duration_ms=round(duration_sec * 1000.0, 2),
                    failure_category=_categorize_failure(msg, tb),
                    message=msg[:500],
                    traceback=tb[:3000],
                )
            )
        elif skipped_el is not None:
            msg = skipped_el.attrib.get("message", "")
            cases.append(
                TestCaseResult(
                    node_id=node_id,
                    name=name,
                    file_path=file_path,
                    status="skipped",
                    duration_ms=round(duration_sec * 1000.0, 2),
                    message=msg[:300],
                )
            )
        else:
            cases.append(
                TestCaseResult(
                    node_id=node_id,
                    name=name,
                    file_path=file_path,
                    status="passed",
                    duration_ms=round(duration_sec * 1000.0, 2),
                )
            )
    return cases


def _build_python_env(repo_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    python_paths = [str(repo_root)]
    for candidate in ("src", "backend", "lib"):
        sub = repo_root / candidate
        if sub.is_dir():
            python_paths.append(str(sub))
    existing = env.get("PYTHONPATH", "")
    if existing:
        python_paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(python_paths)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _resolve_pytest_executable(repo_root: Path) -> list[str]:
    # Prefer repo's own venv pytest if present, otherwise current Python's pytest
    for venv_dir in (".venv", "venv"):
        cand = repo_root / venv_dir / "bin" / "pytest"
        if cand.is_file() and os.access(cand, os.X_OK):
            return [str(cand)]
    # Check if current python has pytest module
    if shutil.which("pytest") and Path(sys.executable).parent.joinpath("pytest").exists():
        return [sys.executable, "-m", "pytest"]
    try:
        import pytest as _pytest  # noqa: F401
        return [sys.executable, "-m", "pytest"]
    except ImportError:
        global_pytest = shutil.which("pytest")
        if global_pytest:
            return [global_pytest]
    return [sys.executable, "-m", "pytest"]


def execute_test_suite(
    repo_path: str | Path,
    inventory: RepositoryInventory,
    text_cache: dict[str, str],
    config: AnalysisConfig,
    rerun_of_run_id: str | None = None,
) -> TestLabResult:
    """Discover tests and optionally execute them if explicitly permitted by user."""
    result = discover_tests(inventory, text_cache)
    result.timeout_seconds = config.test_timeout_seconds
    result.rerun_of_run_id = rerun_of_run_id
    result.selected_node_ids = list(config.selected_test_node_ids)

    if not config.run_tests:
        result.execution_permitted = False
        result.executed = False
        return result

    if not config.user_confirmed_test_execution:
        result.execution_permitted = False
        result.executed = False
        result.execution_warning = (
            "BLOCKED: Test execution was requested without explicit user confirmation. "
            "Set `user_confirmed_test_execution=true` after reviewing the repository to permit subprocess execution."
        )
        logger.warning("Refused to execute tests for %s without explicit user confirmation", repo_path)
        return result

    result.execution_permitted = True

    if not result.discovered_test_files:
        result.executed = False
        result.stdout = "No test files discovered in repository."
        return result

    root = Path(repo_path).expanduser().resolve()
    py_tests = [f for f in result.discovered_test_files if f.endswith(".py")]
    js_tests = [
        f for f in result.discovered_test_files if f.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"))
    ]
    go_tests = [f for f in result.discovered_test_files if f.endswith("_test.go")]
    rust_tests = [f for f in result.discovered_test_files if f.endswith(".rs")]

    if py_tests:
        return _execute_pytest(root, result, config)
    if js_tests and (shutil.which("node") or shutil.which("npm")):
        return _execute_js_tests(root, result, config)
    if go_tests and shutil.which("go"):
        return _execute_go_tests(root, result, config)
    if rust_tests and shutil.which("cargo"):
        return _execute_cargo_tests(root, result, config)

    result.executed = False
    result.stderr = f"No supported local test runner available for frameworks: {result.discovered_frameworks}"
    return result


def _execute_pytest(
    root: Path, result: TestLabResult, config: AnalysisConfig
) -> TestLabResult:
    with tempfile.TemporaryDirectory(prefix="forge_pytest_") as tmpdir:
        xml_path = Path(tmpdir) / "junit.xml"
        cmd = _resolve_pytest_executable(root) + [
            f"--rootdir={root}",
            f"--junitxml={xml_path}",
            "-v",
            "--tb=short",
            "-o",
            "addopts=",
            "--continue-on-collection-errors",
        ]
        has_local_pytest_cfg = any(
            (root / cfg_name).is_file()
            for cfg_name in ("pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini")
        )
        if not has_local_pytest_cfg:
            empty_ini = Path(tmpdir) / "empty_pytest.ini"
            empty_ini.write_text("[pytest]\n", encoding="utf-8")
            cmd.extend(["-c", str(empty_ini)])
        if config.selected_test_node_ids:
            cmd.extend(config.selected_test_node_ids)
        else:
            py_files = [f for f in result.discovered_test_files if f.endswith(".py")]
            if (root / "tests").is_dir() and (root / "validation_fixture").is_dir():
                py_files = [f for f in py_files if not f.startswith("validation_fixture/")]
            cmd.extend(py_files)

        result.framework_used = "pytest"
        result.command = cmd
        result.executed_at = datetime.now(timezone.utc).isoformat()
        env = _build_python_env(root)

        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=config.test_timeout_seconds,
                shell=False,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            result.executed = True
            result.return_code = proc.returncode
            result.timed_out = False
            result.duration_ms = round(elapsed_ms, 2)
            result.stdout = proc.stdout[-25000:]
            result.stderr = proc.stderr[-15000:]
        except subprocess.TimeoutExpired as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            result.executed = True
            result.return_code = -1
            result.timed_out = True
            result.duration_ms = round(elapsed_ms, 2)
            result.stdout = (exc.stdout or "")[-15000:] if isinstance(exc.stdout, str) else ""
            result.stderr = (
                f"Test execution exceeded timeout of {config.test_timeout_seconds}s and was terminated.\n"
                + ((exc.stderr or "")[-10000:] if isinstance(exc.stderr, str) else "")
            )
            result.errors = 1
            result.failure_categories = {"timeout": 1}
            result.test_cases = [
                TestCaseResult(
                    node_id="<suite-timeout>",
                    name="suite_timeout",
                    file_path="",
                    status="error",
                    duration_ms=round(elapsed_ms, 2),
                    failure_category="timeout",
                    message=f"Test suite exceeded timeout of {config.test_timeout_seconds}s",
                )
            ]
            return result

        cases = _parse_junit_xml(xml_path, repo_root=root)
        _finalize_cases(result, cases)

    logger.info(
        "Pytest completed for %s: total=%d passed=%d failed=%d errors=%d (%.1fms)",
        root.name,
        result.total_run,
        result.passed,
        result.failed,
        result.errors,
        result.duration_ms,
    )
    return result


def parse_vitest_or_jest_json(raw_json_text: str, repo_root: Path | None = None) -> list[TestCaseResult]:
    """Parse structured JSON reporter output emitted by Vitest (--reporter=json) or Jest (--json)."""
    cases: list[TestCaseResult] = []
    # Extract JSON object even if leading CLI banner lines exist
    start_idx = raw_json_text.find("{")
    if start_idx == -1:
        return cases
    try:
        data = json.loads(raw_json_text[start_idx:])
    except json.JSONDecodeError:
        return cases

    for suite in data.get("testResults", []) or []:
        suite_file = str(suite.get("name", ""))
        if repo_root is not None and suite_file:
            try:
                suite_file = Path(suite_file).resolve().relative_to(repo_root.resolve()).as_posix()
            except ValueError:
                pass
        for ar in suite.get("assertionResults", []) or []:
            title = str(ar.get("title") or ar.get("fullName") or "unnamed")
            full_name = str(ar.get("fullName") or title)
            raw_status = str(ar.get("status", "failed")).lower()
            status = (
                "passed"
                if raw_status == "passed"
                else "skipped"
                if raw_status in {"pending", "skipped", "todo", "disabled"}
                else "failed"
            )
            dur = float(ar.get("duration") or 0.0)
            fail_msgs = [str(m) for m in (ar.get("failureMessages") or [])]
            joined_msg = "\n".join(fail_msgs).strip()
            first_line = joined_msg.splitlines()[0] if joined_msg else ""
            node_id = f"{suite_file}::{full_name}" if suite_file else full_name
            cases.append(
                TestCaseResult(
                    node_id=node_id,
                    name=title,
                    file_path=suite_file,
                    status=status,
                    duration_ms=round(dur, 2),
                    failure_category=_categorize_failure(first_line, joined_msg) if status == "failed" else None,
                    message=first_line[:500],
                    traceback=joined_msg[:3000],
                )
            )
    return cases


def parse_node_tap_output(stdout: str) -> list[TestCaseResult]:
    """Parse TAP output emitted by `node --test --test-reporter=tap` into structured TestCaseResults."""
    cases: list[TestCaseResult] = []
    lines = stdout.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        # Match leaf test results (skip suite subtest headers followed by `# Subtest:`)
        m = re.match(r"^(\s*)(not ok|ok)\s+\d+\s+-\s+(.+?)(?:\s+#\s*(SKIP|TODO).*)?$", line)
        if m:
            indent, outcome, name, skip_flag = m.group(1), m.group(2), m.group(3).strip(), m.group(4)
            # Check if this is just a file/suite wrapper whose children were already parsed (indented subtests)
            dur = 0.0
            err_lines: list[str] = []
            j = i + 1
            if j < len(lines) and lines[j].strip() == "---":
                j += 1
                while j < len(lines) and lines[j].strip() != "...":
                    yl = lines[j].strip()
                    dm = re.match(r"^duration_ms:\s*([0-9.]+)", yl)
                    if dm:
                        dur = float(dm.group(1))
                    elif any(yl.startswith(k) for k in ("error:", "failureType:", "code:", "stack:", "actual:", "expected:")):
                        err_lines.append(yl)
                    j += 1
                i = j

            # Skip outer file-level summary lines if they end in .js/.ts/.mjs and inner tests already captured
            if indent == "" and re.search(r"\.(?:test|spec)\.(?:m?js|cjs|ts|tsx)$", name):
                i += 1
                continue

            status = "skipped" if skip_flag else ("passed" if outcome == "ok" else "failed")
            tb = "\n".join(err_lines)
            first_msg = err_lines[0] if err_lines else ("" if status == "passed" else f"Test failed: {name}")
            cases.append(
                TestCaseResult(
                    node_id=f"node:test::{name}",
                    name=name,
                    file_path="",
                    status=status,
                    duration_ms=round(dur, 2),
                    failure_category=_categorize_failure(first_msg, tb) if status == "failed" else None,
                    message=first_msg[:500],
                    traceback=tb[:3000],
                )
            )
        i += 1
    return cases


def parse_go_test_json(stdout: str) -> list[TestCaseResult]:
    """Parse line-delimited JSON output from `go test -json ./...`."""
    outputs: dict[tuple[str, str], list[str]] = {}
    cases: list[TestCaseResult] = []
    for raw_line in stdout.splitlines():
        raw_line = raw_line.strip()
        if not raw_line.startswith("{"):
            continue
        try:
            ev = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        test_name = ev.get("Test")
        pkg = str(ev.get("Package", ""))
        if not test_name:
            continue
        key = (pkg, str(test_name))
        action = str(ev.get("Action", ""))
        if action == "output":
            outputs.setdefault(key, []).append(str(ev.get("Output", "")))
        elif action in {"pass", "fail", "skip"}:
            status = "passed" if action == "pass" else ("skipped" if action == "skip" else "failed")
            elapsed_ms = round(float(ev.get("Elapsed") or 0.0) * 1000.0, 2)
            tb = "".join(outputs.get(key, [])).strip()
            msg = next((l.strip() for l in tb.splitlines() if "Error" in l or "FAIL" in l or ".go:" in l), "")
            cases.append(
                TestCaseResult(
                    node_id=f"{pkg}::{test_name}" if pkg else str(test_name),
                    name=str(test_name),
                    file_path=pkg,
                    status=status,
                    duration_ms=elapsed_ms,
                    failure_category=_categorize_failure(msg, tb) if status == "failed" else None,
                    message=msg[:500],
                    traceback=tb[:3000] if status == "failed" else "",
                )
            )
    return cases


def _finalize_cases(result: TestLabResult, cases: list[TestCaseResult]) -> TestLabResult:
    result.test_cases = cases
    result.total_run = len(cases)
    result.passed = sum(1 for c in cases if c.status == "passed")
    result.failed = sum(1 for c in cases if c.status == "failed")
    result.errors = sum(1 for c in cases if c.status == "error")
    result.skipped = sum(1 for c in cases if c.status == "skipped")
    result.failure_categories = dict(
        Counter(c.failure_category for c in cases if c.failure_category)
    )
    return result


def _execute_js_tests(
    root: Path, result: TestLabResult, config: AnalysisConfig
) -> TestLabResult:
    fw = result.discovered_frameworks[0] if result.discovered_frameworks else "node:test"
    js_files = [
        f for f in result.discovered_test_files if f.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"))
    ]

    with tempfile.TemporaryDirectory(prefix="forge_jstest_") as tmpdir:
        json_out = Path(tmpdir) / "report.json"
        use_json_reporter = False

        if fw == "vitest" and (root / "node_modules" / ".bin" / "vitest").exists():
            cmd = [str(root / "node_modules" / ".bin" / "vitest"), "run", "--reporter=json", f"--outputFile={json_out}"]
            if config.selected_test_node_ids:
                names = [nid.split("::", 1)[-1] for nid in config.selected_test_node_ids]
                cmd.extend(["-t", "|".join(re.escape(n) for n in names)])
            use_json_reporter = True
        elif fw == "jest" and (root / "node_modules" / ".bin" / "jest").exists():
            cmd = [str(root / "node_modules" / ".bin" / "jest"), "--json", f"--outputFile={json_out}"]
            if config.selected_test_node_ids:
                names = [nid.split("::", 1)[-1] for nid in config.selected_test_node_ids]
                cmd.extend(["-t", "|".join(re.escape(n) for n in names)])
            use_json_reporter = True
        elif shutil.which("node"):
            fw = "node:test"
            cmd = ["node", "--test", "--test-reporter=tap"]
            if config.selected_test_node_ids:
                names = [nid.split("::", 1)[-1] for nid in config.selected_test_node_ids]
                cmd.extend(["--test-name-pattern", "|".join(re.escape(n) for n in names)])
            cmd.extend(js_files)
        else:
            cmd = ["npm", "test", "--", "--run"]

        result.framework_used = fw
        result.command = cmd
        result.executed_at = datetime.now(timezone.utc).isoformat()
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=config.test_timeout_seconds,
                shell=False,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            result.executed = True
            result.return_code = proc.returncode
            result.duration_ms = round(elapsed_ms, 2)
            result.stdout = proc.stdout[-25000:]
            result.stderr = proc.stderr[-15000:]

            cases: list[TestCaseResult] = []
            if use_json_reporter:
                raw_json = json_out.read_text(encoding="utf-8") if json_out.exists() else proc.stdout
                cases = parse_vitest_or_jest_json(raw_json, repo_root=root)
            elif fw == "node:test":
                cases = parse_node_tap_output(proc.stdout)

            if cases:
                return _finalize_cases(result, cases)

            if proc.returncode == 0:
                result.passed = max(1, result.discovered_test_count)
                result.total_run = result.passed
            else:
                result.failed = 1
                result.total_run = 1
                result.failure_categories = {_categorize_failure(proc.stdout, proc.stderr): 1}
        except subprocess.TimeoutExpired:
            result.executed = True
            result.timed_out = True
            result.return_code = -1
            result.duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            result.errors = 1
            result.failure_categories = {"timeout": 1}
    return result


def _execute_go_tests(
    root: Path, result: TestLabResult, config: AnalysisConfig
) -> TestLabResult:
    cmd = ["go", "test", "-json", "./..."]
    if config.selected_test_node_ids:
        names = [nid.split("::", 1)[-1] for nid in config.selected_test_node_ids]
        cmd.extend(["-run", "^(" + "|".join(re.escape(n) for n in names) + ")$"])
    result.framework_used = "go test"
    result.command = cmd
    result.executed_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=config.test_timeout_seconds,
            shell=False,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        result.executed = True
        result.return_code = proc.returncode
        result.duration_ms = round(elapsed_ms, 2)
        result.stdout = proc.stdout[-25000:]
        result.stderr = proc.stderr[-15000:]
        cases = parse_go_test_json(proc.stdout)
        if cases:
            return _finalize_cases(result, cases)
        if proc.returncode != 0:
            result.errors = 1
            result.failure_categories = {_categorize_failure(proc.stdout, proc.stderr): 1}
    except subprocess.TimeoutExpired:
        result.executed = True
        result.timed_out = True
        result.return_code = -1
        result.duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        result.errors = 1
        result.failure_categories = {"timeout": 1}
    return result


def parse_cargo_test_output(stdout: str) -> list[TestCaseResult]:
    """Parse standard `cargo test` output (and nightly JSON events if present) into TestCaseResults."""
    cases: list[TestCaseResult] = []
    # Support cargo JSON events if emitted
    for raw in stdout.splitlines():
        s = raw.strip()
        if s.startswith("{") and '"type":"test"' in s.replace(" ", ""):
            try:
                ev = json.loads(s)
                if ev.get("type") == "test" and ev.get("event") in {"ok", "failed", "ignored"}:
                    name = str(ev.get("name", "unnamed"))
                    status = (
                        "passed"
                        if ev["event"] == "ok"
                        else ("skipped" if ev["event"] == "ignored" else "failed")
                    )
                    tb = str(ev.get("stdout", ""))
                    cases.append(
                        TestCaseResult(
                            node_id=f"cargo::{name}",
                            name=name,
                            file_path="",
                            status=status,
                            duration_ms=round(float(ev.get("exec_time", 0.0) or 0.0) * 1000.0, 2),
                            failure_category=_categorize_failure(tb, tb) if status == "failed" else None,
                            message=tb.splitlines()[0][:500] if tb else "",
                            traceback=tb[:3000],
                        )
                    )
            except json.JSONDecodeError:
                pass
    if cases:
        return cases

    # Standard stable `cargo test` line format: `test module::test_name ... ok|FAILED|ignored`
    for m in re.finditer(r"^test\s+([^\s]+)\s+\.\.\.\s+(ok|FAILED|ignored)\s*$", stdout, re.M):
        name, outcome = m.group(1), m.group(2)
        status = "passed" if outcome == "ok" else ("skipped" if outcome == "ignored" else "failed")
        cases.append(
            TestCaseResult(
                node_id=f"cargo::{name}",
                name=name,
                file_path="",
                status=status,
                failure_category="assertion_failure" if status == "failed" else None,
                message="" if status == "passed" else f"Rust test {outcome}: {name}",
            )
        )
    return cases


def _execute_cargo_tests(
    root: Path, result: TestLabResult, config: AnalysisConfig
) -> TestLabResult:
    cmd = ["cargo", "test", "--", "--nocapture"]
    if config.selected_test_node_ids:
        names = [nid.split("::", 1)[-1] for nid in config.selected_test_node_ids]
        cmd = ["cargo", "test", *names]
    result.framework_used = "cargo test"
    result.command = cmd
    result.executed_at = datetime.now(timezone.utc).isoformat()
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=config.test_timeout_seconds,
            shell=False,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        result.executed = True
        result.return_code = proc.returncode
        result.duration_ms = round(elapsed_ms, 2)
        result.stdout = proc.stdout[-25000:]
        result.stderr = proc.stderr[-15000:]
        cases = parse_cargo_test_output(proc.stdout)
        if cases:
            return _finalize_cases(result, cases)
        if proc.returncode != 0:
            result.errors = 1
            result.failure_categories = {_categorize_failure(proc.stdout, proc.stderr): 1}
    except subprocess.TimeoutExpired:
        result.executed = True
        result.timed_out = True
        result.return_code = -1
        result.duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        result.errors = 1
        result.failure_categories = {"timeout": 1}
    return result
