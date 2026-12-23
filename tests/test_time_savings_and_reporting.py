"""Tests for MODULE E (Time Savings) and MODULE F (Automatic Documentation Generator)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from forge.config import AnalysisConfig, ManualBaselineConfig
from forge.engine.orchestrator import ForgeOrchestrator


REQUIRED_REPORTS = {
    "README.md",
    "PROJECT_INVENTORY.md",
    "ARCHITECTURE_REPORT.md",
    "SECURITY_REPORT.md",
    "TEST_REPORT.md",
    "DEPENDENCY_REPORT.md",
    "ENGINEERING_SUMMARY.md",
}


def test_time_savings_and_custom_baseline_recalculation(
    orchestrator: ForgeOrchestrator,
    validation_fixture_path: Path,
) -> None:
    run = orchestrator.execute_analysis(validation_fixture_path, config=AnalysisConfig())
    ts = run.time_savings

    assert ts.total_actual_ms > 0
    assert ts.total_manual_baseline_minutes >= 45.0
    assert ts.estimated_time_saved_minutes == round(
        ts.total_manual_baseline_minutes - ts.total_actual_minutes, 2
    )
    assert len(ts.operations) >= 5
    for op in ts.operations:
        assert op.started_at
        assert op.completed_at
        assert op.duration_ms >= 0
        assert op.baseline_formula

    # Adjust baseline minutes and verify actual durations are untouched while manual/saved update
    custom = ManualBaselineConfig(
        repository_inventory_base_min=20.0,
        repository_inventory_per_10_files_min=2.0,
        code_diagnostics_base_min=25.0,
        code_diagnostics_per_10_files_min=3.0,
        security_inspection_base_min=20.0,
        security_inspection_per_10_files_min=2.0,
        test_lab_base_min=15.0,
        documentation_generation_base_min=25.0,
        reproducibility_export_base_min=10.0,
    )
    updated = orchestrator.update_run_baseline(run.run_id, custom, save_as_default=True)
    assert updated.time_savings.total_actual_ms == ts.total_actual_ms
    assert updated.time_savings.total_manual_baseline_minutes > ts.total_manual_baseline_minutes
    assert updated.time_savings.estimated_time_saved_minutes > ts.estimated_time_saved_minutes


def test_all_seven_reports_generated_honestly_with_valid_checksums(
    orchestrator: ForgeOrchestrator,
    validation_fixture_path: Path,
) -> None:
    # Run WITHOUT test execution first -> TEST_REPORT must NOT claim tests passed!
    run = orchestrator.execute_analysis(
        validation_fixture_path, config=AnalysisConfig(run_tests=False)
    )
    assert set(run.reports.keys()) == REQUIRED_REPORTS

    for fname, rep in run.reports.items():
        computed = hashlib.sha256(rep.content.encode("utf-8")).hexdigest()
        assert rep.sha256 == computed
        assert run.report_checksums[fname] == computed
        assert rep.size_bytes == len(rep.content.encode("utf-8"))

    test_doc = run.reports["TEST_REPORT.md"].content
    assert "Tests were NOT executed" in test_doc

    sec_doc = run.reports["SECURITY_REPORT.md"].content
    assert "NOT a complete penetration test" in sec_doc
    assert "CVE-2020-14343" in sec_doc

    # Now execute tests with explicit confirmation -> TEST_REPORT must reflect actual 3 passed / 3 failed
    updated = orchestrator.execute_tests_for_run(
        run.run_id, user_confirmed=True
    )
    test_doc_after = updated.reports["TEST_REPORT.md"].content
    assert "Executed (`pytest`)" in test_doc_after
    assert "| Passed | 3 |" in test_doc_after
    assert "| Failed | 3 |" in test_doc_after
