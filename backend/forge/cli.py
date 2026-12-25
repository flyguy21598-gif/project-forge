"""Command-Line Interface for PROJECT FORGE."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from forge import __app_name__, __version__
from forge.api.app import create_app
from forge.config import AnalysisConfig, AppSettings, load_analysis_config
from forge.engine.orchestrator import ForgeOrchestrator
from datetime import datetime, timezone
from forge.analyzers.security import LOCAL_VULN_ADVISORIES, load_osv_advisories_from_path
from forge.logging_config import configure_logging
from forge.metrics.health_score import render_health_badge_svg
from forge.models import SEVERITY_ORDER
from forge.reporting.exporter import (
    export_run_csv,
    export_run_json,
    export_run_sarif,
    format_comparison_markdown,
)
from forge.reporting.html_report import export_run_html
from forge.storage.sqlite_store import ForgeStore


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forge",
        description=f"{__app_name__} v{__version__} — Local-first software engineering automation platform",
    )
    parser.add_argument("--version", action="version", version=f"{__app_name__} {__version__}")
    parser.add_argument("--db", type=str, default=None, help="Path to SQLite database file")
    parser.add_argument("--log-level", type=str, default="INFO", help="Logging level (DEBUG, INFO, WARNING, ERROR)")
    parser.add_argument("--json-logs", action="store_true", help="Emit structured JSON logs to stderr")

    sub = parser.add_subparsers(dest="command", required=True)

    # serve
    p_serve = sub.add_parser("serve", help="Launch PROJECT FORGE web dashboard and REST API")
    p_serve.add_argument("--host", type=str, default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)

    # inspect
    p_inspect = sub.add_parser("inspect", help="Inspect a local repository")
    p_inspect.add_argument("repo_path", type=str, help="Path to local repository directory")
    p_inspect.add_argument("--config", type=str, default=None, help="Optional JSON analysis config path")
    p_inspect.add_argument("--run-tests", action="store_true", help="Attempt to execute discovered tests")
    p_inspect.add_argument(
        "--confirm-test-execution",
        action="store_true",
        help="Explicitly confirm execution of local repository test code",
    )
    p_inspect.add_argument("--output-dir", type=str, default=None, help="Write generated reports & JSON/CSV/SARIF/SVG exports to directory")
    p_inspect.add_argument("--sarif-out", type=str, default=None, help="Write SARIF 2.1.0 report directly to this file path")
    p_inspect.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low"],
        default=None,
        help="Exit with code 2 if any diagnostic or security finding meets or exceeds this severity",
    )
    p_inspect.add_argument("--json", dest="print_json", action="store_true", help="Print JSON summary to stdout")

    # list
    p_list = sub.add_parser("list", help="List persisted analysis runs")
    p_list.add_argument("--limit", type=int, default=25)

    # reproduce
    p_repro = sub.add_parser("reproduce", help="Reproduce a previous run using its saved config")
    p_repro.add_argument("run_id", type=str)
    p_repro.add_argument("--output-dir", type=str, default=None)

    # compare
    p_cmp = sub.add_parser("compare", help="Compare two persisted runs")
    p_cmp.add_argument("base_run_id", type=str)
    p_cmp.add_argument("target_run_id", type=str)
    p_cmp.add_argument("--json", dest="print_json", action="store_true")
    p_cmp.add_argument(
        "--markdown-summary",
        action="store_true",
        help="Output a GitHub-Flavored Markdown pull request comparison table",
    )

    # export
    p_exp = sub.add_parser("export", help="Export a persisted run as JSON, CSV, SARIF 2.1.0, HTML, or SVG badge")
    p_exp.add_argument("run_id", type=str)
    p_exp.add_argument("--format", choices=["json", "csv", "sarif", "html", "badge"], default="json")
    p_exp.add_argument(
        "--dataset",
        choices=["diagnostics", "security", "tests", "inventory", "operations"],
        default="diagnostics",
    )
    p_exp.add_argument("--out", type=str, default=None, help="Output file path (prints to stdout if omitted)")

    # advisories (Issue #1: offline OSV importer)
    p_adv = sub.add_parser("advisories", help="Manage offline OSV vulnerability advisories stored in SQLite")
    adv_sub = p_adv.add_subparsers(dest="advisories_command", required=True)
    p_adv_imp = adv_sub.add_parser("import", help="Import an OSV JSON file or directory of OSV JSON files")
    p_adv_imp.add_argument("osv_path", type=str, help="Path to OSV JSON file or directory")
    adv_sub.add_parser("list", help="List built-in and custom imported advisories")
    adv_sub.add_parser("clear", help="Remove all custom imported advisories")

    return parser


def _write_run_outputs(run, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, report in run.reports.items():
        (output_dir / filename).write_text(report.content, encoding="utf-8")
    (output_dir / f"{run.run_id}.json").write_text(export_run_json(run), encoding="utf-8")
    (output_dir / f"{run.run_id}.sarif").write_text(export_run_sarif(run), encoding="utf-8")
    (output_dir / "report.html").write_text(export_run_html(run), encoding="utf-8")
    (output_dir / "health-badge.svg").write_text(
        render_health_badge_svg(run.health_score), encoding="utf-8"
    )
    for ds in ("diagnostics", "security", "tests", "inventory", "operations"):
        (output_dir / f"{run.run_id}_{ds}.csv").write_text(
            export_run_csv(run, dataset=ds), encoding="utf-8"
        )


def _check_ci_gate(run, fail_on: str | None) -> bool:
    """Return True if any diagnostic or security finding meets or exceeds fail_on severity."""
    if not fail_on:
        return False
    threshold = SEVERITY_ORDER[fail_on]
    for d in run.diagnostics:
        if SEVERITY_ORDER.get(d.severity.value, 99) <= threshold:
            return True
    for s in run.security_findings:
        if SEVERITY_ORDER.get(s.severity.value, 99) <= threshold:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    configure_logging(level=args.log_level, json_format=args.json_logs)

    settings = AppSettings(
        db_path=Path(args.db) if args.db else None,
        log_level=args.log_level,
    )

    if args.command == "serve":
        settings.host = args.host
        settings.port = args.port
        app = create_app(settings=settings)
        uvicorn.run(app, host=args.host, port=args.port, log_level=args.log_level.lower())
        return 0

    store = ForgeStore(settings.resolved_db_path())
    orchestrator = ForgeOrchestrator(store)

    if args.command == "advisories":
        if args.advisories_command == "import":
            records = load_osv_advisories_from_path(args.osv_path)
            count = store.upsert_advisories(records, datetime.now(timezone.utc).isoformat())
            print(f"Imported {count} offline OSV advisory record(s) into {store.db_path}")
            return 0
        if args.advisories_command == "list":
            custom = store.list_advisories()
            builtin_total = sum(len(v) for v in LOCAL_VULN_ADVISORIES.values())
            print(f"Built-in curated advisories: {builtin_total}")
            print(f"Custom imported OSV advisories: {len(custom)}")
            for a in custom:
                print(f"  - [{a.ecosystem}] {a.package_name} < {a.fixed_version} ({a.advisory_id}, {a.severity.value})")
            return 0
        if args.advisories_command == "clear":
            deleted = store.clear_advisories()
            print(f"Cleared {deleted} custom imported advisory record(s).")
            return 0

    if args.command == "inspect":
        cfg: AnalysisConfig = load_analysis_config(args.config)
        if args.run_tests:
            cfg.run_tests = True
        if args.confirm_test_execution:
            cfg.user_confirmed_test_execution = True

        run = orchestrator.execute_analysis(args.repo_path, config=cfg)
        if args.output_dir:
            _write_run_outputs(run, Path(args.output_dir))
        if args.sarif_out:
            sarif_path = Path(args.sarif_out)
            sarif_path.parent.mkdir(parents=True, exist_ok=True)
            sarif_path.write_text(export_run_sarif(run), encoding="utf-8")

        if args.print_json:
            print(export_run_json(run, include_report_bodies=False))
        else:
            print(f"Run ID:            {run.run_id}")
            print(f"Repository:        {run.repo_name} ({run.repo_path})")
            print(f"Fingerprint:       {run.project_fingerprint}")
            print(f"Health Score:      {run.health_score.grade} ({run.health_score.score}/100)")
            print(f"Files / Lines:     {run.inventory.total_files} files / {run.inventory.total_lines} lines")
            print(f"Diagnostics:       {len(run.diagnostics)} findings")
            print(f"Security:          {len(run.security_findings)} findings")
            if run.test_result.executed:
                print(
                    f"Tests Executed:    {run.test_result.passed} passed, {run.test_result.failed} failed, "
                    f"{run.test_result.errors} errors ({run.test_result.duration_ms:.1f} ms)"
                )
            else:
                print(
                    f"Tests Discovered:  {run.test_result.discovered_test_count} (not executed; pass --run-tests --confirm-test-execution to run)"
                )
            print(
                f"Time Savings:      Actual {run.time_savings.total_actual_ms:.1f} ms vs "
                f"{run.time_savings.total_manual_baseline_minutes:.2f} min manual baseline "
                f"(Est. saved: {run.time_savings.estimated_time_saved_minutes:.2f} min)"
            )
            print(f"Reports Generated: {len(run.reports)}")

        if _check_ci_gate(run, args.fail_on):
            print(
                f"CI Gate Failed: findings at or above severity '{args.fail_on}' detected.",
                file=sys.stderr,
            )
            return 2
        return 0

    if args.command == "list":
        runs = store.list_runs(limit=args.limit)
        if not runs:
            print("No persisted runs found.")
            return 0
        for r in runs:
            print(
                f"{r.run_id} | {r.created_at} | {r.repo_name} | {r.health_grade}({r.health_score}) | "
                f"diag={r.diagnostic_count} | sec={r.security_count} | "
                f"tests={'YES' if r.tests_executed else 'NO'} "
                f"({r.tests_passed}P/{r.tests_failed}F/{r.tests_errors}E) | saved={r.estimated_saved_minutes:.1f}m"
            )
        return 0

    if args.command == "reproduce":
        run = orchestrator.reproduce_run(args.run_id)
        if args.output_dir:
            _write_run_outputs(run, Path(args.output_dir))
        print(f"Reproduced {args.run_id} -> new Run ID: {run.run_id} (fingerprint={run.project_fingerprint[:16]})")
        return 0

    if args.command == "compare":
        cmp = orchestrator.compare_runs(args.base_run_id, args.target_run_id)
        if args.markdown_summary:
            print(format_comparison_markdown(cmp))
        elif args.print_json:
            print(json.dumps(cmp.model_dump(mode="json"), indent=2))
        else:
            print(f"Comparison: {cmp.base_run_id} -> {cmp.target_run_id}")
            print(f"Same Fingerprint:  {cmp.same_fingerprint}")
            print(f"Env Differences:   {len(cmp.environmental_differences)}")
            print(
                f"Diagnostics Delta: resolved={len(cmp.diagnostic_delta.resolved)}, "
                f"persisting={len(cmp.diagnostic_delta.persisting)}, new={len(cmp.diagnostic_delta.newly_introduced)}"
            )
            print(
                f"Security Delta:    resolved={len(cmp.security_delta.resolved)}, "
                f"persisting={len(cmp.security_delta.persisting)}, new={len(cmp.security_delta.newly_introduced)}"
            )
            print(
                f"Tests Delta:       newly_passing={len(cmp.test_delta.newly_passing)}, "
                f"newly_failing={len(cmp.test_delta.newly_failing)}, still_failing={len(cmp.test_delta.still_failing)}"
            )
        return 0

    if args.command == "export":
        run = store.get_run(args.run_id)
        if run is None:
            print(f"Run not found: {args.run_id}", file=sys.stderr)
            return 1
        if args.format == "json":
            output = export_run_json(run)
        elif args.format == "sarif":
            output = export_run_sarif(run)
        elif args.format == "html":
            output = export_run_html(run)
        elif args.format == "badge":
            output = render_health_badge_svg(run.health_score)
        else:
            output = export_run_csv(run, dataset=args.dataset)
        if args.out:
            Path(args.out).write_text(output, encoding="utf-8")
            print(f"Exported to {args.out}")
        else:
            print(output)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
