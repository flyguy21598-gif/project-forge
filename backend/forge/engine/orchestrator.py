"""End-to-end execution orchestrator coordinating Modules A through G."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from forge.analyzers.diagnostics import run_code_diagnostics
from forge.analyzers.repository import analyze_repository
from forge.analyzers.security import run_security_inspection
from forge.config import AnalysisConfig, ManualBaselineConfig
from forge.logging_config import get_logger
from forge.metrics.health_score import compute_health_score
from forge.metrics.time_savings import OperationTracker, recalculate_time_savings
from forge.models import (
    ExecutionLogEntry,
    RunComparison,
    RunRecord,
)
from forge.reporting.docs_generator import generate_all_reports
from forge.reporting.exporter import capture_tool_environment, compare_run_records
from forge.storage.sqlite_store import ForgeStore
from forge.testing.lab import execute_test_suite

logger = get_logger("engine.orchestrator")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short = uuid.uuid4().hex[:8]
    return f"forge-{stamp}-{short}"


class ForgeOrchestrator:
    """Executes, persists, reproduces, and compares PROJECT FORGE analysis cycles."""

    def __init__(self, store: ForgeStore) -> None:
        self.store = store

    def execute_analysis(
        self,
        repo_path: str | Path,
        config: AnalysisConfig | None = None,
        reproduced_from_run_id: str | None = None,
        rerun_of_run_id: str | None = None,
    ) -> RunRecord:
        """Execute a full local analysis run and persist it to SQLite."""
        resolved_path = Path(repo_path).expanduser().resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"Repository path does not exist: {resolved_path}")
        if not resolved_path.is_dir():
            raise NotADirectoryError(f"Repository path is not a directory: {resolved_path}")

        if config is None:
            saved_baseline = self.store.get_baseline_config()
            config = AnalysisConfig(manual_baseline=saved_baseline)

        run_id = _new_run_id()
        created_at = _utc_now()
        logs: list[ExecutionLogEntry] = []

        def _log(stage: str, message: str, level: str = "INFO") -> None:
            logs.append(
                ExecutionLogEntry(
                    timestamp=_utc_now(),
                    level=level,
                    stage=stage,
                    message=message,
                )
            )
            logger.info("[%s] [%s] %s", run_id, stage, message)

        tracker = OperationTracker(config.manual_baseline)
        _log("init", f"Starting PROJECT FORGE run for {resolved_path}")
        if reproduced_from_run_id:
            _log("init", f"Reproducing configuration from previous run {reproduced_from_run_id}")

        # MODULE A — Repository Intelligence
        tracker.start("repository_intelligence")
        inventory, text_cache = analyze_repository(resolved_path, config)
        tracker.finish(
            "repository_intelligence",
            files_examined=inventory.total_files,
            findings_produced=len(inventory.missing_documentation)
            + len(inventory.suspicious_or_unused_files)
            + len(inventory.duplicated_blocks),
            results_generated=1,
        )
        _log(
            "repository_intelligence",
            f"Indexed {inventory.total_files} files ({inventory.total_lines} lines), fingerprint={inventory.project_fingerprint[:16]}",
        )

        # MODULE B — Automated Code Diagnostics
        tracker.start("code_diagnostics")
        diagnostics = run_code_diagnostics(inventory, text_cache, config)
        tracker.finish(
            "code_diagnostics",
            files_examined=inventory.total_files,
            findings_produced=len(diagnostics),
            results_generated=len(diagnostics),
        )
        _log("code_diagnostics", f"Produced {len(diagnostics)} evidence-based diagnostic findings")

        # MODULE D — Security Inspection (built-in + custom SQLite OSV advisories)
        tracker.start("security_inspection")
        custom_advisories = self.store.list_advisories()
        security_findings = run_security_inspection(
            inventory, text_cache, custom_advisories=custom_advisories
        )
        tracker.finish(
            "security_inspection",
            files_examined=inventory.total_files,
            findings_produced=len(security_findings),
            results_generated=len(security_findings),
        )
        _log(
            "security_inspection",
            f"Produced {len(security_findings)} static security indicators / advisory matches (custom OSV advisories loaded: {len(custom_advisories)})",
        )

        # MODULE C — Automated Testing Laboratory
        tracker.start("testing_laboratory")
        test_result = execute_test_suite(
            resolved_path,
            inventory,
            text_cache,
            config,
            rerun_of_run_id=rerun_of_run_id,
        )
        tracker.finish(
            "testing_laboratory",
            files_examined=len(test_result.discovered_test_files),
            findings_produced=test_result.failed + test_result.errors,
            tests_executed=test_result.total_run if test_result.executed else 0,
            results_generated=1,
        )
        if test_result.executed:
            _log(
                "testing_laboratory",
                f"Executed {test_result.total_run} tests ({test_result.passed} passed, {test_result.failed} failed, {test_result.errors} errors)",
            )
        else:
            _log(
                "testing_laboratory",
                f"Discovered {test_result.discovered_test_count} tests across {len(test_result.discovered_test_files)} files (not executed)",
            )

        # Capture reproducibility environment
        tracker.start("reproducibility_and_persistence")
        environment = capture_tool_environment()

        # Build preliminary time-savings before doc generation so ENGINEERING_SUMMARY.md has accurate metrics
        prelim_time = tracker.build_report()

        # MODULE F — Automatic Documentation Generator
        reports = {}
        if config.generate_reports:
            tracker.start("documentation_generation")
            reports = generate_all_reports(
                run_id=run_id,
                inventory=inventory,
                diagnostics=diagnostics,
                security_findings=security_findings,
                security_disclaimer=RunRecord.model_fields["security_disclaimer"].default,
                test_result=test_result,
                time_savings=prelim_time,
                environment=environment,
            )
            tracker.finish(
                "documentation_generation",
                files_examined=inventory.total_files,
                results_generated=len(reports),
            )
            _log("documentation_generation", f"Generated {len(reports)} Markdown reports")

        tracker.finish(
            "reproducibility_and_persistence",
            files_examined=inventory.total_files,
            results_generated=len(reports) + 1,
        )
        final_time_savings = tracker.build_report()
        health_score = compute_health_score(
            inventory, diagnostics, security_findings, test_result
        )

        # Refresh README.md & ENGINEERING_SUMMARY.md with final complete time-savings figures
        if config.generate_reports:
            reports = generate_all_reports(
                run_id=run_id,
                inventory=inventory,
                diagnostics=diagnostics,
                security_findings=security_findings,
                security_disclaimer=RunRecord.model_fields["security_disclaimer"].default,
                test_result=test_result,
                time_savings=final_time_savings,
                environment=environment,
            )

        report_checksums = {name: rep.sha256 for name, rep in reports.items()}
        completed_at = _utc_now()

        has_issues = bool(diagnostics or security_findings or test_result.failed or test_result.errors)
        status = "completed_with_findings" if has_issues else "completed"
        _log(
            "complete",
            f"Run {run_id} finished with status={status}, health={health_score.grade} ({health_score.score}/100)",
        )

        record = RunRecord(
            run_id=run_id,
            created_at=created_at,
            completed_at=completed_at,
            status=status,
            repo_path=str(resolved_path),
            repo_name=inventory.repo_name,
            project_fingerprint=inventory.project_fingerprint,
            reproduced_from_run_id=reproduced_from_run_id,
            config_snapshot=config,
            environment=environment,
            inventory=inventory,
            diagnostics=diagnostics,
            security_findings=security_findings,
            test_result=test_result,
            time_savings=final_time_savings,
            health_score=health_score,
            reports=reports,
            report_checksums=report_checksums,
            execution_log=logs,
        )
        self.store.save_run(record)
        return record

    def execute_tests_for_run(
        self,
        run_id: str,
        *,
        user_confirmed: bool,
        selected_node_ids: list[str] | None = None,
        timeout_seconds: int | None = None,
        create_new_run: bool = False,
    ) -> RunRecord:
        """Execute (or re-run failed) tests for a previously inspected repository."""
        existing = self.store.get_run(run_id)
        if existing is None:
            raise KeyError(f"Run not found: {run_id}")

        updated_cfg = existing.config_snapshot.model_copy(
            update={
                "run_tests": True,
                "user_confirmed_test_execution": user_confirmed,
                "selected_test_node_ids": list(selected_node_ids or []),
                "test_timeout_seconds": timeout_seconds or existing.config_snapshot.test_timeout_seconds,
            }
        )

        if create_new_run:
            return self.execute_analysis(
                existing.repo_path,
                config=updated_cfg,
                reproduced_from_run_id=run_id,
                rerun_of_run_id=run_id,
            )

        # Otherwise run tests against the repository and update the run record cleanly
        repo_root = Path(existing.repo_path)
        inventory, text_cache = analyze_repository(repo_root, updated_cfg)
        tracker = OperationTracker(updated_cfg.manual_baseline)
        tracker.start("testing_laboratory")
        test_result = execute_test_suite(
            repo_root,
            inventory,
            text_cache,
            updated_cfg,
            rerun_of_run_id=run_id if selected_node_ids else None,
        )
        new_test_op = tracker.finish(
            "testing_laboratory",
            files_examined=len(test_result.discovered_test_files),
            findings_produced=test_result.failed + test_result.errors,
            tests_executed=test_result.total_run if test_result.executed else 0,
            results_generated=1,
        )

        # Replace testing_laboratory operation record and rebuild time_savings
        other_ops = [
            op for op in existing.time_savings.operations if op.operation_name != "testing_laboratory"
        ]
        other_ops.append(new_test_op)
        updated_ts = recalculate_time_savings(
            existing.time_savings.model_copy(update={"operations": other_ops}),
            updated_cfg.manual_baseline,
        )
        updated_health = compute_health_score(
            existing.inventory, existing.diagnostics, existing.security_findings, test_result
        )

        reports = existing.reports
        if updated_cfg.generate_reports:
            reports = generate_all_reports(
                run_id=existing.run_id,
                inventory=existing.inventory,
                diagnostics=existing.diagnostics,
                security_findings=existing.security_findings,
                security_disclaimer=existing.security_disclaimer,
                test_result=test_result,
                time_savings=updated_ts,
                environment=existing.environment,
            )

        logs = list(existing.execution_log)
        logs.append(
            ExecutionLogEntry(
                timestamp=_utc_now(),
                level="INFO",
                stage="testing_laboratory",
                message=(
                    f"User-confirmed test execution finished: {test_result.passed} passed, "
                    f"{test_result.failed} failed, {test_result.errors} errors ({test_result.duration_ms:.1f}ms)"
                    if test_result.executed
                    else f"Test execution blocked/skipped: {test_result.execution_warning}"
                ),
            )
        )

        updated = existing.model_copy(
            update={
                "completed_at": _utc_now(),
                "config_snapshot": updated_cfg,
                "test_result": test_result,
                "time_savings": updated_ts,
                "health_score": updated_health,
                "reports": reports,
                "report_checksums": {k: v.sha256 for k, v in reports.items()},
                "execution_log": logs,
            }
        )
        self.store.save_run(updated)
        return updated

    def reproduce_run(
        self,
        run_id: str,
        override_confirm_tests: bool | None = None,
    ) -> RunRecord:
        """Re-execute a previous run using its exact saved configuration snapshot."""
        original = self.store.get_run(run_id)
        if original is None:
            raise KeyError(f"Run not found: {run_id}")

        cfg = original.config_snapshot.model_copy(deep=True)
        if override_confirm_tests is not None:
            cfg.user_confirmed_test_execution = override_confirm_tests
            if not override_confirm_tests:
                cfg.run_tests = False

        return self.execute_analysis(
            repo_path=original.repo_path,
            config=cfg,
            reproduced_from_run_id=original.run_id,
        )

    def update_run_baseline(
        self, run_id: str, new_baseline: ManualBaselineConfig, save_as_default: bool = True
    ) -> RunRecord:
        """Recalculate a run's time-savings report with user-adjusted manual baseline minutes."""
        existing = self.store.get_run(run_id)
        if existing is None:
            raise KeyError(f"Run not found: {run_id}")

        if save_as_default:
            self.store.save_baseline_config(new_baseline, _utc_now())

        updated_ts = recalculate_time_savings(existing.time_savings, new_baseline)
        updated_cfg = existing.config_snapshot.model_copy(update={"manual_baseline": new_baseline})
        reports = existing.reports
        if updated_cfg.generate_reports:
            reports = generate_all_reports(
                run_id=existing.run_id,
                inventory=existing.inventory,
                diagnostics=existing.diagnostics,
                security_findings=existing.security_findings,
                security_disclaimer=existing.security_disclaimer,
                test_result=existing.test_result,
                time_savings=updated_ts,
                environment=existing.environment,
            )

        updated = existing.model_copy(
            update={
                "config_snapshot": updated_cfg,
                "time_savings": updated_ts,
                "reports": reports,
                "report_checksums": {k: v.sha256 for k, v in reports.items()},
            }
        )
        self.store.save_run(updated)
        return updated

    def compare_runs(self, base_run_id: str, target_run_id: str) -> RunComparison:
        """Compare two persisted runs."""
        base = self.store.get_run(base_run_id)
        if base is None:
            raise KeyError(f"Base run not found: {base_run_id}")
        target = self.store.get_run(target_run_id)
        if target is None:
            raise KeyError(f"Target run not found: {target_run_id}")
        return compare_run_records(base, target)
