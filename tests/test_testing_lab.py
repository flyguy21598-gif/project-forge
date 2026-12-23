"""Tests for MODULE C (Automated Testing Laboratory)."""

from __future__ import annotations

from pathlib import Path

from forge.analyzers.repository import analyze_repository
from forge.config import AnalysisConfig
from forge.testing.lab import discover_tests, execute_test_suite


def test_discovery_does_not_execute_code(validation_fixture_path: Path) -> None:
    inv, text_cache = analyze_repository(validation_fixture_path, AnalysisConfig())
    disc = discover_tests(inv, text_cache)

    assert "pytest" in disc.discovered_frameworks
    assert "tests/test_calculator.py" in disc.discovered_test_files
    assert "tests/test_broken_import.py" in disc.discovered_test_files
    assert disc.discovered_test_count >= 6
    assert disc.executed is False
    assert disc.execution_permitted is False

    # Missing test recommendations should flag untested_power in src/calculator.py and untested modules
    rec_files = {r.source_file for r in disc.missing_test_recommendations}
    assert "src/calculator.py" in rec_files
    calc_rec = next(r for r in disc.missing_test_recommendations if r.source_file == "src/calculator.py")
    assert "untested_power" in calc_rec.untested_symbols


def test_blocks_execution_without_explicit_confirmation(validation_fixture_path: Path) -> None:
    cfg = AnalysisConfig(run_tests=True, user_confirmed_test_execution=False)
    inv, text_cache = analyze_repository(validation_fixture_path, cfg)
    res = execute_test_suite(validation_fixture_path, inv, text_cache, cfg)

    assert res.executed is False
    assert res.execution_permitted is False
    assert "BLOCKED" in res.execution_warning


def test_executes_tests_and_categorizes_failures_when_confirmed(
    validation_fixture_path: Path,
) -> None:
    cfg = AnalysisConfig(run_tests=True, user_confirmed_test_execution=True)
    inv, text_cache = analyze_repository(validation_fixture_path, cfg)
    res = execute_test_suite(validation_fixture_path, inv, text_cache, cfg)

    assert res.executed is True
    assert res.execution_permitted is True
    assert res.framework_used == "pytest"
    assert res.duration_ms > 0
    assert res.passed == 3
    assert res.failed == 3
    assert res.total_run == 6
    assert res.return_code != 0
    assert "assertion_failure" in res.failure_categories
    assert "type_or_value_error" in res.failure_categories
    assert "import_error" in res.failure_categories
    assert res.stdout.strip() != ""


def test_rerun_failed_tests_only(validation_fixture_path: Path) -> None:
    cfg_all = AnalysisConfig(run_tests=True, user_confirmed_test_execution=True)
    inv, text_cache = analyze_repository(validation_fixture_path, cfg_all)
    full = execute_test_suite(validation_fixture_path, inv, text_cache, cfg_all)
    failed_ids = [c.node_id for c in full.test_cases if c.status in {"failed", "error"}]
    assert len(failed_ids) == 3

    cfg_rerun = AnalysisConfig(
        run_tests=True,
        user_confirmed_test_execution=True,
        selected_test_node_ids=failed_ids,
    )
    rerun = execute_test_suite(validation_fixture_path, inv, text_cache, cfg_rerun)
    assert rerun.executed is True
    assert rerun.total_run == 3
    assert rerun.passed == 0
    assert rerun.failed == 3


def test_subprocess_timeout_enforcement(tmp_path: Path) -> None:
    repo = tmp_path / "slow_repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_slow.py").write_text(
        "import time\n\ndef test_hangs():\n    time.sleep(15)\n    assert True\n",
        encoding="utf-8",
    )
    cfg = AnalysisConfig(
        run_tests=True,
        user_confirmed_test_execution=True,
        test_timeout_seconds=5,
    )
    inv, text_cache = analyze_repository(repo, cfg)
    res = execute_test_suite(repo, inv, text_cache, cfg)

    assert res.executed is True
    assert res.timed_out is True
    assert res.failure_categories.get("timeout") == 1
