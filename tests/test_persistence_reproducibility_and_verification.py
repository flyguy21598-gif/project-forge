"""Tests for SQLite persistence across restarts, MODULE G reproducibility, exports, and fix verification."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from forge.config import AnalysisConfig
from forge.engine.orchestrator import ForgeOrchestrator
from forge.reporting.exporter import export_run_csv, export_run_json
from forge.storage.sqlite_store import ForgeStore


def test_persistence_survives_store_restart(
    temp_db_path: Path, validation_fixture_path: Path
) -> None:
    store_1 = ForgeStore(temp_db_path)
    orch_1 = ForgeOrchestrator(store_1)
    run = orch_1.execute_analysis(
        validation_fixture_path,
        config=AnalysisConfig(run_tests=True, user_confirmed_test_execution=True),
    )

    # Simulate complete process restart with fresh ForgeStore instance reading same SQLite file
    store_2 = ForgeStore(temp_db_path)
    loaded = store_2.get_run(run.run_id)
    assert loaded is not None
    assert loaded.run_id == run.run_id
    assert loaded.project_fingerprint == run.project_fingerprint
    assert len(loaded.diagnostics) == len(run.diagnostics)
    assert len(loaded.security_findings) == len(run.security_findings)
    assert loaded.test_result.passed == 3
    assert loaded.test_result.failed == 3

    # Verify normalized child tables match
    counts = store_2.query_indexed_counts(run.run_id)
    assert counts["diagnostics"] == len(run.diagnostics)
    assert counts["security"] == len(run.security_findings)
    assert counts["operations"] == len(run.time_savings.operations)


def test_reproduce_run_matches_identical_findings_and_checksums(
    orchestrator: ForgeOrchestrator, validation_fixture_path: Path
) -> None:
    run1 = orchestrator.execute_analysis(
        validation_fixture_path,
        config=AnalysisConfig(run_tests=True, user_confirmed_test_execution=True),
    )
    run2 = orchestrator.reproduce_run(run1.run_id)

    assert run2.run_id != run1.run_id
    assert run2.reproduced_from_run_id == run1.run_id
    assert run2.project_fingerprint == run1.project_fingerprint
    assert {d.finding_id for d in run1.diagnostics} == {d.finding_id for d in run2.diagnostics}
    assert {s.finding_id for s in run1.security_findings} == {
        s.finding_id for s in run2.security_findings
    }

    cmp = orchestrator.compare_runs(run1.run_id, run2.run_id)
    assert cmp.same_fingerprint is True
    assert cmp.exact_reproduction_possible is True
    assert len(cmp.environmental_differences) == 0
    assert len(cmp.diagnostic_delta.resolved) == 0
    assert len(cmp.diagnostic_delta.newly_introduced) == 0


def test_verification_proves_fixed_defects_are_resolved(
    orchestrator: ForgeOrchestrator, mutable_fixture_copy: Path
) -> None:
    """Fix real planted defects in a temp copy of validation_fixture and verify Forge proves resolution."""
    cfg = AnalysisConfig(run_tests=True, user_confirmed_test_execution=True)
    before = orchestrator.execute_analysis(mutable_fixture_copy, config=cfg)

    # Fix 1: Syntax error in src/broken_syntax.py
    (mutable_fixture_copy / "src" / "broken_syntax.py").write_text(
        "def compute_broken_total(values):\n    total = 0\n    for item in values:\n        total += item\n    return total\n",
        encoding="utf-8",
    )
    # Fix 2: Broken JSON in config/broken_config.json
    (mutable_fixture_copy / "config" / "broken_config.json").write_text(
        '{"service_name": "fixture-api", "port": 9000, "trailing_comma_error": false}\n',
        encoding="utf-8",
    )
    # Fix 3: Failing assertion test in tests/test_calculator.py
    test_calc = mutable_fixture_copy / "tests" / "test_calculator.py"
    test_calc.write_text(
        test_calc.read_text(encoding="utf-8").replace("== 999", "== 6"),
        encoding="utf-8",
    )
    # Fix 4: Security DEBUG = True in config/app_settings.py
    settings_py = mutable_fixture_copy / "config" / "app_settings.py"
    settings_py.write_text(
        settings_py.read_text(encoding="utf-8").replace("DEBUG = True", "DEBUG = False"),
        encoding="utf-8",
    )

    after = orchestrator.execute_analysis(mutable_fixture_copy, config=cfg)
    cmp = orchestrator.compare_runs(before.run_id, after.run_id)

    assert cmp.same_fingerprint is False
    resolved_diag_rules = {d["rule_id"] for d in cmp.diagnostic_delta.resolved}
    assert "DIAG-SYNTAX-001" in resolved_diag_rules
    assert "DIAG-CONFIG-001" in resolved_diag_rules

    resolved_sec_rules = {s["rule_id"] for s in cmp.security_delta.resolved}
    assert "SEC-CFG-001" in resolved_sec_rules

    assert any("test_subtract_deliberate_assertion_failure" in t for t in cmp.test_delta.newly_passing)
    assert cmp.test_delta.summary_target["passed"] == cmp.test_delta.summary_base["passed"] + 1


def test_json_and_csv_exports_all_datasets(
    orchestrator: ForgeOrchestrator, validation_fixture_path: Path
) -> None:
    run = orchestrator.execute_analysis(
        validation_fixture_path,
        config=AnalysisConfig(run_tests=True, user_confirmed_test_execution=True),
    )

    raw_json = export_run_json(run)
    parsed = json.loads(raw_json)
    assert parsed["run_id"] == run.run_id
    assert parsed["project_fingerprint"] == run.project_fingerprint
    assert len(parsed["diagnostics"]) == len(run.diagnostics)
    assert len(parsed["report_checksums"]) == 7

    for dataset, expected_min_rows in (
        ("diagnostics", len(run.diagnostics)),
        ("security", len(run.security_findings)),
        ("tests", len(run.test_result.test_cases)),
        ("inventory", len(run.inventory.files)),
        ("operations", len(run.time_savings.operations)),
    ):
        csv_text = export_run_csv(run, dataset=dataset)
        rows = list(csv.reader(io.StringIO(csv_text)))
        assert len(rows) == expected_min_rows + 1  # header + data rows
