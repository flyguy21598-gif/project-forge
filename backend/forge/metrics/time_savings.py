"""MODULE E — Engineering Time Savings Measurement Engine.

Measures actual wall-clock execution time for every pipeline operation and compares
against an explicitly documented, user-adjustable manual engineering baseline.
Never fabricates metrics or execution durations.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from forge.config import ManualBaselineConfig
from forge.models import OperationRecord, TimeSavingsReport


def _compute_baseline_for_operation(
    operation_name: str,
    files_examined: int,
    tests_executed: int,
    results_generated: int,
    baseline: ManualBaselineConfig,
) -> tuple[float, str]:
    """Return (manual_baseline_minutes, transparent_formula_description)."""
    scale_10 = files_examined / 10.0

    if operation_name == "repository_intelligence":
        mins = baseline.repository_inventory_base_min + scale_10 * baseline.repository_inventory_per_10_files_min
        formula = (
            f"{baseline.repository_inventory_base_min:.1f} min base + "
            f"({files_examined} files / 10) × {baseline.repository_inventory_per_10_files_min:.1f} min"
        )
        return round(mins, 2), formula

    if operation_name == "code_diagnostics":
        mins = baseline.code_diagnostics_base_min + scale_10 * baseline.code_diagnostics_per_10_files_min
        formula = (
            f"{baseline.code_diagnostics_base_min:.1f} min base + "
            f"({files_examined} files / 10) × {baseline.code_diagnostics_per_10_files_min:.1f} min"
        )
        return round(mins, 2), formula

    if operation_name == "security_inspection":
        mins = baseline.security_inspection_base_min + scale_10 * baseline.security_inspection_per_10_files_min
        formula = (
            f"{baseline.security_inspection_base_min:.1f} min base + "
            f"({files_examined} files / 10) × {baseline.security_inspection_per_10_files_min:.1f} min"
        )
        return round(mins, 2), formula

    if operation_name == "testing_laboratory":
        if tests_executed > 0:
            mins = baseline.test_lab_base_min
            formula = f"{baseline.test_lab_base_min:.1f} min manual test discovery, run, and failure triage"
        else:
            # Discovery-only is ~40% of full test execution baseline
            mins = round(baseline.test_lab_base_min * 0.4, 2)
            formula = f"40% × {baseline.test_lab_base_min:.1f} min (test discovery & gap analysis only; tests not executed)"
        return round(mins, 2), formula

    if operation_name == "documentation_generation":
        if results_generated > 0:
            mins = baseline.documentation_generation_base_min
            formula = (
                f"{baseline.documentation_generation_base_min:.1f} min manual authoring of "
                f"{results_generated} engineering reports"
            )
        else:
            mins = 0.0
            formula = "0.0 min (report generation disabled)"
        return round(mins, 2), formula

    if operation_name == "reproducibility_and_persistence":
        mins = baseline.reproducibility_export_base_min
        formula = f"{baseline.reproducibility_export_base_min:.1f} min manual environment capture, checksums, and logging"
        return round(mins, 2), formula

    return 0.0, "0.0 min (unclassified operation)"


class OperationTracker:
    """Records exact start/end timestamps, durations, and throughput per operation."""

    def __init__(self, baseline_config: ManualBaselineConfig) -> None:
        self.baseline_config = baseline_config
        self._records: list[OperationRecord] = []
        self._active: dict[str, tuple[str, float]] = {}

    def start(self, operation_name: str) -> None:
        self._active[operation_name] = (
            datetime.now(timezone.utc).isoformat(),
            time.perf_counter(),
        )

    def finish(
        self,
        operation_name: str,
        *,
        files_examined: int = 0,
        findings_produced: int = 0,
        tests_executed: int = 0,
        results_generated: int = 0,
    ) -> OperationRecord:
        started_at, t0 = self._active.pop(
            operation_name, (datetime.now(timezone.utc).isoformat(), time.perf_counter())
        )
        completed_at = datetime.now(timezone.utc).isoformat()
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        actual_min = duration_ms / 60000.0

        manual_min, formula = _compute_baseline_for_operation(
            operation_name,
            files_examined=files_examined,
            tests_executed=tests_executed,
            results_generated=results_generated,
            baseline=self.baseline_config,
        )
        saved_min = round(manual_min - actual_min, 4)

        rec = OperationRecord(
            operation_name=operation_name,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            files_examined=files_examined,
            findings_produced=findings_produced,
            tests_executed=tests_executed,
            results_generated=results_generated,
            manual_baseline_minutes=manual_min,
            estimated_saved_minutes=saved_min,
            baseline_formula=formula,
        )
        self._records.append(rec)
        return rec

    def build_report(self) -> TimeSavingsReport:
        return build_time_savings_report(self._records, self.baseline_config)


def build_time_savings_report(
    operations: list[OperationRecord],
    baseline_config: ManualBaselineConfig,
) -> TimeSavingsReport:
    total_ms = round(sum(op.duration_ms for op in operations), 2)
    total_actual_min = round(total_ms / 60000.0, 4)
    total_manual_min = round(sum(op.manual_baseline_minutes for op in operations), 2)
    saved_min = round(total_manual_min - total_actual_min, 2)
    return TimeSavingsReport(
        operations=operations,
        total_actual_ms=total_ms,
        total_actual_minutes=total_actual_min,
        total_manual_baseline_minutes=total_manual_min,
        estimated_time_saved_minutes=saved_min,
        baseline_config=baseline_config,
    )


def recalculate_time_savings(
    existing_report: TimeSavingsReport,
    new_baseline: ManualBaselineConfig,
) -> TimeSavingsReport:
    """Recompute manual baseline comparison and estimated time saved using updated user baselines.

    Preserves all actual recorded wall-clock durations and operation telemetry unmodified.
    """
    updated_ops: list[OperationRecord] = []
    for op in existing_report.operations:
        manual_min, formula = _compute_baseline_for_operation(
            op.operation_name,
            files_examined=op.files_examined,
            tests_executed=op.tests_executed,
            results_generated=op.results_generated,
            baseline=new_baseline,
        )
        actual_min = op.duration_ms / 60000.0
        updated_ops.append(
            op.model_copy(
                update={
                    "manual_baseline_minutes": manual_min,
                    "estimated_saved_minutes": round(manual_min - actual_min, 4),
                    "baseline_formula": formula,
                }
            )
        )
    return build_time_savings_report(updated_ops, new_baseline)
