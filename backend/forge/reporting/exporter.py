"""MODULE G — Reproducibility, Export, and Run Comparison Engine.

Captures runtime environment metadata and tool versions, produces JSON and CSV exports,
and compares repeated executions to verify whether findings were resolved and document
any environmental differences that affect exact reproducibility.
"""

from __future__ import annotations

import csv
import io
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from html import escape
from typing import Any

from forge import __version__
from forge.metrics.health_score import render_health_badge_svg
from forge.models import (
    EnvironmentDiff,
    FindingDelta,
    RunComparison,
    RunRecord,
    TestDelta,
    ToolEnvironment,
)


def _probe_version(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            shell=False,
        )
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0][:120] if out else f"exit:{proc.returncode}"
    except Exception:
        return "unavailable"


def capture_tool_environment() -> ToolEnvironment:
    """Record exact runtime environment and external tool versions for reproducibility."""
    tool_versions: dict[str, str] = {}
    tool_versions["python"] = sys.version.split()[0]
    tool_versions["pytest"] = _probe_version([sys.executable, "-m", "pytest", "--version"])
    if shutil.which("git"):
        tool_versions["git"] = _probe_version(["git", "--version"])
    if shutil.which("node"):
        tool_versions["node"] = _probe_version(["node", "--version"])
    if shutil.which("npm"):
        tool_versions["npm"] = _probe_version(["npm", "--version"])
    if shutil.which("go"):
        tool_versions["go"] = _probe_version(["go", "version"])

    return ToolEnvironment(
        forge_version=__version__,
        python_version=platform.python_version(),
        platform=platform.platform(),
        os_release=f"{platform.system()} {platform.release()} ({platform.machine()})",
        hostname=socket.gethostname(),
        working_directory=os.getcwd(),
        tool_versions=tool_versions,
    )


def export_run_json(run: RunRecord, include_report_bodies: bool = True) -> str:
    """Export a complete, self-contained reproducible JSON record."""
    data = run.model_dump(mode="json")
    if not include_report_bodies:
        data["reports"] = {
            name: {k: v for k, v in rep.items() if k != "content"}
            for name, rep in data.get("reports", {}).items()
        }
    return json.dumps(data, indent=2, sort_keys=False)


def export_run_csv(run: RunRecord, dataset: str = "diagnostics") -> str:
    """Export a run's structured dataset to CSV.

    Supported datasets: 'diagnostics', 'security', 'tests', 'inventory', 'operations'.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)

    if dataset == "diagnostics":
        writer.writerow(
            [
                "run_id",
                "finding_id",
                "rule_id",
                "category",
                "severity",
                "evidence_status",
                "file_path",
                "line_number",
                "title",
                "explanation",
                "suggested_fix",
                "verification_method",
            ]
        )
        for d in run.diagnostics:
            writer.writerow(
                [
                    run.run_id,
                    d.finding_id,
                    d.rule_id,
                    d.category,
                    d.severity.value,
                    d.evidence_status,
                    d.file_path,
                    d.line_number or "",
                    d.title,
                    d.explanation,
                    d.suggested_fix,
                    d.verification_method,
                ]
            )

    elif dataset == "security":
        writer.writerow(
            [
                "run_id",
                "finding_id",
                "rule_id",
                "category",
                "severity",
                "classification",
                "cwe",
                "owasp",
                "file_path",
                "line_number",
                "title",
                "evidence",
                "suggested_fix",
                "verification_method",
            ]
        )
        for s in run.security_findings:
            writer.writerow(
                [
                    run.run_id,
                    s.finding_id,
                    s.rule_id,
                    s.category,
                    s.severity.value,
                    s.classification,
                    s.cwe or "",
                    s.owasp or "",
                    s.file_path,
                    s.line_number or "",
                    s.title,
                    s.evidence,
                    s.suggested_fix,
                    s.verification_method,
                ]
            )

    elif dataset == "tests":
        writer.writerow(
            [
                "run_id",
                "node_id",
                "name",
                "file_path",
                "status",
                "duration_ms",
                "failure_category",
                "message",
            ]
        )
        for tc in run.test_result.test_cases:
            writer.writerow(
                [
                    run.run_id,
                    tc.node_id,
                    tc.name,
                    tc.file_path,
                    tc.status,
                    tc.duration_ms,
                    tc.failure_category or "",
                    tc.message,
                ]
            )

    elif dataset == "inventory":
        writer.writerow(
            [
                "run_id",
                "path",
                "language",
                "lines",
                "size_bytes",
                "is_test",
                "is_config",
                "sha256",
            ]
        )
        for f in run.inventory.files:
            writer.writerow(
                [
                    run.run_id,
                    f.path,
                    f.language,
                    f.lines,
                    f.size_bytes,
                    f.is_test,
                    f.is_config,
                    f.sha256,
                ]
            )

    elif dataset == "operations":
        writer.writerow(
            [
                "run_id",
                "operation_name",
                "started_at",
                "completed_at",
                "duration_ms",
                "files_examined",
                "findings_produced",
                "tests_executed",
                "results_generated",
                "manual_baseline_minutes",
                "estimated_saved_minutes",
                "baseline_formula",
            ]
        )
        for op in run.time_savings.operations:
            writer.writerow(
                [
                    run.run_id,
                    op.operation_name,
                    op.started_at,
                    op.completed_at,
                    op.duration_ms,
                    op.files_examined,
                    op.findings_produced,
                    op.tests_executed,
                    op.results_generated,
                    op.manual_baseline_minutes,
                    op.estimated_saved_minutes,
                    op.baseline_formula,
                ]
            )
    else:
        raise ValueError(
            f"Unsupported CSV dataset '{dataset}'. Choose from: diagnostics, security, tests, inventory, operations."
        )

    return buf.getvalue()


def _html_summary_table(headers: list[str], rows: list[list[Any]]) -> str:
    """Render a static table, escaping every value as text."""
    head = "".join(f'<th scope="col">{escape(value)}</th>' for value in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(value) if value is not None else '')}</td>" for value in row) + "</tr>"
        for row in rows
    )
    if not body:
        body = f'<tr><td colspan="{len(headers)}">No entries recorded.</td></tr>'
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def export_run_html(run: RunRecord) -> str:
    """Export a concise, offline HTML summary of a persisted run.

    This deliberately excludes raw source evidence, test output, logs, and
    environment metadata. No JavaScript, external assets, or target execution
    is needed to view the report.
    """
    diagnostics = _html_summary_table(
        ["ID", "Severity", "Evidence status", "File", "Line", "Finding"],
        [
            [d.finding_id, d.severity.value, d.evidence_status, d.file_path, d.line_number, d.title]
            for d in run.diagnostics
        ],
    )
    security = _html_summary_table(
        ["ID", "Severity", "Classification", "File", "Line", "Indicator", "CWE", "OWASP"],
        [
            [s.finding_id, s.severity.value, s.classification, s.file_path,
             s.line_number, s.title, s.cwe, s.owasp]
            for s in run.security_findings
        ],
    )
    tests = _html_summary_table(
        ["Name", "File", "Status", "Duration (ms)", "Failure category"],
        [
            [t.name, t.file_path, t.status, t.duration_ms, t.failure_category]
            for t in run.test_result.test_cases
        ],
    )
    test_result = run.test_result
    if not test_result.executed:
        test_summary = "Tests not run."
    else:
        test_summary = (
            f"Test execution {'timed out' if test_result.timed_out else 'recorded'}. "
            f"Passed: {test_result.passed}; failed: {test_result.failed}; "
            f"errors: {test_result.errors}; skipped: {test_result.skipped}."
        )

    savings = _html_summary_table(
        ["Operation", "Duration (ms)", "Files examined", "Findings produced", "Tests executed",
         "Results generated", "Manual baseline (min)", "Estimated saved (min)"],
        [
            [op.operation_name, op.duration_ms, op.files_examined, op.findings_produced,
             op.tests_executed, op.results_generated, op.manual_baseline_minutes, op.estimated_saved_minutes]
            for op in run.time_savings.operations
        ],
    )
    totals = run.time_savings
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PROJECT FORGE report</title>
<style>
body {{ font: 16px system-ui, sans-serif; color: #172033; background: #fff;
        max-width: 90rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }}
h1, h2 {{ line-height: 1.2; }}
table {{ border-collapse: collapse; width: 100%; margin-bottom: 1.5rem; }}
th, td {{ border: 1px solid #d5dce5; padding: .5rem; text-align: left;
          overflow-wrap: anywhere; vertical-align: top; }}
th {{ background: #f0f3f8; }}
.table-wrap {{ overflow-x: auto; }}
</style>
</head>
<body>
<h1>PROJECT FORGE report</h1>
<p>Offline summary for {escape(run.repo_name)}. Run {escape(run.run_id)}.
Status: {escape(run.status)}.</p>
<h2>Health score</h2>
{render_health_badge_svg(run.health_score)}
<h2>Diagnostics</h2>
<div class="table-wrap">{diagnostics}</div>
<h2>Security indicators</h2>
<p>Static inspection and local advisory matches are indicators, not a penetration test.</p>
<div class="table-wrap">{security}</div>
<h2>Test results</h2>
<p>{escape(test_summary)}</p>
<div class="table-wrap">{tests}</div>
<h2>Time savings</h2>
<p>Measured duration: {escape(str(totals.total_actual_ms))} ms.
Estimated manual baseline: {escape(str(totals.total_manual_baseline_minutes))} minutes.
Estimated time saved: {escape(str(totals.estimated_time_saved_minutes))} minutes.</p>
<p>Time savings are estimates based on a configurable manual baseline, not measured manual effort.</p>
<div class="table-wrap">{savings}</div>
<p>This concise summary omits raw evidence, output, logs, and environment details.
Use the existing export formats for further details.</p>
</body>
</html>
"""


def _sarif_level(severity: str) -> str:
    if severity in {"critical", "high"}:
        return "error"
    if severity == "medium":
        return "warning"
    return "note"


def export_run_sarif(run: RunRecord) -> str:
    """Export diagnostics and security findings as SARIF 2.1.0 JSON for GitHub Code Scanning."""
    rules_by_id: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    def _register_rule(rule_id: str, title: str, help_text: str, category: str, cwe: str | None = None) -> None:
        if rule_id in rules_by_id:
            return
        tags = [category, "project-forge"]
        if cwe:
            tags.append(cwe)
        rules_by_id[rule_id] = {
            "id": rule_id,
            "name": rule_id,
            "shortDescription": {"text": title[:160]},
            "help": {"text": help_text},
            "properties": {"tags": tags},
        }

    for d in run.diagnostics:
        _register_rule(
            d.rule_id,
            f"[{d.category}] {d.rule_id}",
            f"{d.suggested_fix} Verification: {d.verification_method}",
            d.category,
        )
        results.append(
            {
                "ruleId": d.rule_id,
                "level": _sarif_level(d.severity.value),
                "message": {"text": f"{d.title} — {d.explanation}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": d.file_path},
                            "region": {
                                "startLine": max(1, d.line_number or 1),
                                **(
                                    {"endLine": d.end_line}
                                    if d.end_line and d.end_line >= (d.line_number or 1)
                                    else {}
                                ),
                            },
                        }
                    }
                ],
                "partialFingerprints": {"primaryLocationLineHash": d.finding_id},
                "properties": {
                    "domain": "diagnostics",
                    "severity": d.severity.value,
                    "evidence_status": d.evidence_status,
                },
            }
        )

    for s in run.security_findings:
        _register_rule(
            s.rule_id,
            f"[security/{s.category}] {s.rule_id}",
            f"{s.suggested_fix} Verification: {s.verification_method}",
            s.category,
            cwe=s.cwe,
        )
        results.append(
            {
                "ruleId": s.rule_id,
                "level": _sarif_level(s.severity.value),
                "message": {"text": f"{s.title} ({s.classification}) — {s.explanation}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": s.file_path},
                            "region": {"startLine": max(1, s.line_number or 1)},
                        }
                    }
                ],
                "partialFingerprints": {"primaryLocationLineHash": s.finding_id},
                "properties": {
                    "domain": "security",
                    "severity": s.severity.value,
                    "classification": s.classification,
                    "cwe": s.cwe,
                    "owasp": s.owasp,
                },
            }
        )

    sarif_doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "PROJECT FORGE",
                        "version": run.environment.forge_version,
                        "informationUri": "https://github.com/flyguy21598-gif/project-forge",
                        "rules": list(rules_by_id.values()),
                    }
                },
                "automationDetails": {
                    "id": f"project-forge/{run.run_id}",
                    "description": {
                        "text": f"Fingerprint: {run.project_fingerprint} | Repo: {run.repo_name}"
                    },
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif_doc, indent=2)


def _summarize_finding(f: Any) -> dict[str, Any]:
    return {
        "finding_id": f.finding_id,
        "rule_id": f.rule_id,
        "category": f.category,
        "severity": f.severity.value,
        "file_path": f.file_path,
        "line_number": f.line_number,
        "title": f.title,
    }


def _compute_finding_delta(base_list: list[Any], target_list: list[Any]) -> FindingDelta:
    base_map = {f.finding_id: f for f in base_list}
    target_map = {f.finding_id: f for f in target_list}

    resolved = [_summarize_finding(base_map[fid]) for fid in base_map if fid not in target_map]
    persisting = [_summarize_finding(target_map[fid]) for fid in target_map if fid in base_map]
    newly = [_summarize_finding(target_map[fid]) for fid in target_map if fid not in base_map]
    return FindingDelta(resolved=resolved, persisting=persisting, newly_introduced=newly)


def _compute_env_diffs(base: RunRecord, target: RunRecord) -> list[EnvironmentDiff]:
    diffs: list[EnvironmentDiff] = []

    if base.environment.forge_version != target.environment.forge_version:
        diffs.append(
            EnvironmentDiff(
                field="forge_version",
                base_value=base.environment.forge_version,
                target_value=target.environment.forge_version,
                impact="Analyzer rules or thresholds may differ between PROJECT FORGE versions.",
            )
        )
    if base.environment.python_version != target.environment.python_version:
        diffs.append(
            EnvironmentDiff(
                field="python_version",
                base_value=base.environment.python_version,
                target_value=target.environment.python_version,
                impact="Stdlib module list, AST syntax support, and test execution may vary across Python versions.",
            )
        )
    if base.environment.os_release != target.environment.os_release:
        diffs.append(
            EnvironmentDiff(
                field="os_release",
                base_value=base.environment.os_release,
                target_value=target.environment.os_release,
                impact="OS-specific behaviors, paths, and timing may differ.",
            )
        )

    all_tools = sorted(
        set(base.environment.tool_versions.keys()) | set(target.environment.tool_versions.keys())
    )
    for tool in all_tools:
        bv = base.environment.tool_versions.get(tool, "absent")
        tv = target.environment.tool_versions.get(tool, "absent")
        if bv != tv:
            diffs.append(
                EnvironmentDiff(
                    field=f"tool:{tool}",
                    base_value=bv,
                    target_value=tv,
                    impact=f"Tool `{tool}` version changed; test discovery or execution behavior may differ.",
                )
            )

    # Config snapshot differences (excluding baseline minutes which don't affect findings)
    base_cfg = base.config_snapshot.model_dump()
    target_cfg = target.config_snapshot.model_dump()
    for key in (
        "min_duplicate_lines",
        "max_function_lines",
        "max_cyclomatic_complexity",
        "run_tests",
        "test_timeout_seconds",
        "ignore_dirs",
    ):
        if base_cfg.get(key) != target_cfg.get(key):
            diffs.append(
                EnvironmentDiff(
                    field=f"config:{key}",
                    base_value=str(base_cfg.get(key)),
                    target_value=str(target_cfg.get(key)),
                    impact=f"Analysis configuration `{key}` differs between runs, preventing exact 1:1 reproduction.",
                )
            )

    if base.project_fingerprint != target.project_fingerprint:
        diffs.append(
            EnvironmentDiff(
                field="project_fingerprint",
                base_value=base.project_fingerprint[:16],
                target_value=target.project_fingerprint[:16],
                impact="Repository file contents changed between runs (expected when verifying fixes).",
            )
        )

    return diffs


def compare_run_records(base: RunRecord, target: RunRecord) -> RunComparison:
    """Compare two RunRecords to verify problem resolution and track reproducibility deltas."""
    env_diffs = _compute_env_diffs(base, target)
    diag_delta = _compute_finding_delta(base.diagnostics, target.diagnostics)
    sec_delta = _compute_finding_delta(base.security_findings, target.security_findings)

    base_cases = {tc.node_id: tc.status for tc in base.test_result.test_cases}
    target_cases = {tc.node_id: tc.status for tc in target.test_result.test_cases}

    newly_passing: list[str] = []
    newly_failing: list[str] = []
    still_failing: list[str] = []
    still_passing: list[str] = []

    for nid in sorted(set(base_cases.keys()) & set(target_cases.keys())):
        bs = base_cases[nid]
        ts = target_cases[nid]
        if bs in {"failed", "error"} and ts == "passed":
            newly_passing.append(nid)
        elif bs == "passed" and ts in {"failed", "error"}:
            newly_failing.append(nid)
        elif bs in {"failed", "error"} and ts in {"failed", "error"}:
            still_failing.append(nid)
        elif bs == "passed" and ts == "passed":
            still_passing.append(nid)

    added_tests = sorted(set(target_cases.keys()) - set(base_cases.keys()))
    removed_tests = sorted(set(base_cases.keys()) - set(target_cases.keys()))

    test_delta = TestDelta(
        base_executed=base.test_result.executed,
        target_executed=target.test_result.executed,
        newly_passing=newly_passing,
        newly_failing=newly_failing,
        still_failing=still_failing,
        still_passing=still_passing,
        added_tests=added_tests,
        removed_tests=removed_tests,
        summary_base={
            "total": base.test_result.total_run,
            "passed": base.test_result.passed,
            "failed": base.test_result.failed,
            "errors": base.test_result.errors,
            "skipped": base.test_result.skipped,
        },
        summary_target={
            "total": target.test_result.total_run,
            "passed": target.test_result.passed,
            "failed": target.test_result.failed,
            "errors": target.test_result.errors,
            "skipped": target.test_result.skipped,
        },
    )

    same_fp = base.project_fingerprint == target.project_fingerprint
    exact_repro = same_fp and len(env_diffs) == 0

    return RunComparison(
        base_run_id=base.run_id,
        target_run_id=target.run_id,
        base_repo_path=base.repo_path,
        target_repo_path=target.repo_path,
        same_repository=base.repo_path == target.repo_path,
        same_fingerprint=same_fp,
        base_fingerprint=base.project_fingerprint,
        target_fingerprint=target.project_fingerprint,
        exact_reproduction_possible=exact_repro,
        environmental_differences=env_diffs,
        diagnostic_delta=diag_delta,
        security_delta=sec_delta,
        test_delta=test_delta,
        metrics_delta={
            "diagnostics_before": len(base.diagnostics),
            "diagnostics_after": len(target.diagnostics),
            "diagnostics_net_change": len(target.diagnostics) - len(base.diagnostics),
            "security_before": len(base.security_findings),
            "security_after": len(target.security_findings),
            "security_net_change": len(target.security_findings) - len(base.security_findings),
            "files_before": base.inventory.total_files,
            "files_after": target.inventory.total_files,
            "actual_ms_before": base.time_savings.total_actual_ms,
            "actual_ms_after": target.time_savings.total_actual_ms,
            "health_score_before": base.health_score.score,
            "health_score_after": target.health_score.score,
        },
    )


def format_comparison_markdown(cmp: RunComparison) -> str:
    """Format a RunComparison as a concise GitHub Pull Request Markdown summary comment."""
    fp_badge = "IDENTICAL" if cmp.same_fingerprint else "CHANGED"
    diag_net = cmp.metrics_delta.get("diagnostics_net_change", 0)
    sec_net = cmp.metrics_delta.get("security_net_change", 0)
    score_before = cmp.metrics_delta.get("health_score_before", "N/A")
    score_after = cmp.metrics_delta.get("health_score_after", "N/A")

    lines = [
        "## PROJECT FORGE — Run Verification Summary",
        "",
        f"- **Base Run:** `{cmp.base_run_id}` (`{cmp.base_fingerprint[:12]}`)",
        f"- **Target Run:** `{cmp.target_run_id}` (`{cmp.target_fingerprint[:12]}`)",
        f"- **Fingerprint:** `{fp_badge}` | **Exact Reproduction:** `{'Yes' if cmp.exact_reproduction_possible else 'No'}`",
        f"- **Health Score:** `{score_before}` → `{score_after}`",
        "",
        "| Domain | Resolved | Persisting | Newly Introduced | Net Change |",
        "| --- | ---: | ---: | ---: | ---: |",
        f"| Code Diagnostics | {len(cmp.diagnostic_delta.resolved)} | {len(cmp.diagnostic_delta.persisting)} | {len(cmp.diagnostic_delta.newly_introduced)} | {diag_net:+d} |",
        f"| Security Inspection | {len(cmp.security_delta.resolved)} | {len(cmp.security_delta.persisting)} | {len(cmp.security_delta.newly_introduced)} | {sec_net:+d} |",
    ]

    if cmp.test_delta.base_executed or cmp.test_delta.target_executed:
        lines.extend(
            [
                "",
                "### Test Suite Delta",
                f"- **Newly Passing:** {len(cmp.test_delta.newly_passing)} | **Newly Failing:** {len(cmp.test_delta.newly_failing)} | **Still Failing:** {len(cmp.test_delta.still_failing)}",
            ]
        )

    if cmp.diagnostic_delta.resolved or cmp.security_delta.resolved:
        lines.extend(["", "<details>", "<summary>Resolved Findings</summary>", ""])
        for item in cmp.diagnostic_delta.resolved[:20]:
            lines.append(f"- [DIAG/{item['severity'].upper()}] `{item['file_path']}:{item['line_number'] or 1}` — {item['title']}")
        for item in cmp.security_delta.resolved[:20]:
            lines.append(f"- [SEC/{item['severity'].upper()}] `{item['file_path']}:{item['line_number'] or 1}` — {item['title']}")
        lines.extend(["", "</details>"])

    if cmp.diagnostic_delta.newly_introduced or cmp.security_delta.newly_introduced:
        lines.extend(["", "<details>", "<summary>Newly Introduced Findings</summary>", ""])
        for item in cmp.diagnostic_delta.newly_introduced[:20]:
            lines.append(f"- [DIAG/{item['severity'].upper()}] `{item['file_path']}:{item['line_number'] or 1}` — {item['title']}")
        for item in cmp.security_delta.newly_introduced[:20]:
            lines.append(f"- [SEC/{item['severity'].upper()}] `{item['file_path']}:{item['line_number'] or 1}` — {item['title']}")
        lines.extend(["", "</details>"])

    if cmp.environmental_differences:
        lines.extend(["", f"### Environmental / Config Differences ({len(cmp.environmental_differences)})"])
        for diff in cmp.environmental_differences:
            lines.append(f"- `{diff.field}`: `{diff.base_value}` → `{diff.target_value}` — {diff.impact}")

    lines.append("")
    return "\n".join(lines)
