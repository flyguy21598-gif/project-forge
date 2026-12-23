"""Edge cases, error handling, config diffing, and stress tests for PROJECT FORGE."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from forge.config import AnalysisConfig
from forge.engine.orchestrator import ForgeOrchestrator
from forge.storage.sqlite_store import ForgeStore


def test_empty_repository_handled_gracefully(
    orchestrator: ForgeOrchestrator, tmp_path: Path
) -> None:
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    run = orchestrator.execute_analysis(empty_repo)

    assert run.inventory.total_files == 0
    assert run.inventory.total_lines == 0
    assert len(run.reports) == 7
    assert run.test_result.discovered_test_count == 0


def test_binary_and_non_utf8_files_do_not_crash_analyzers(
    orchestrator: ForgeOrchestrator, tmp_path: Path
) -> None:
    repo = tmp_path / "mixed_bytes_repo"
    repo.mkdir()
    (repo / "image.bin").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\xff\xfe")
    (repo / "latin1.py").write_bytes(b"# caf\xe9\ndef greet():\n    return 'ok'\n")
    (repo / "bad.yaml").write_text("key: [unclosed\n  nested: :\n", encoding="utf-8")
    (repo / "bad.toml").write_text("[section\ninvalid = ==\n", encoding="utf-8")

    run = orchestrator.execute_analysis(repo)
    assert run.inventory.total_files == 4
    bin_rec = next(f for f in run.inventory.files if f.path == "image.bin")
    assert bin_rec.is_binary is True

    rules = {d.rule_id for d in run.diagnostics}
    assert "DIAG-CONFIG-002" in rules  # invalid TOML
    assert "DIAG-CONFIG-003" in rules  # invalid YAML


def test_conflicting_dependency_versions_detected(
    orchestrator: ForgeOrchestrator, tmp_path: Path
) -> None:
    repo = tmp_path / "conflict_repo"
    repo.mkdir()
    (repo / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["requests==2.32.0"]\n',
        encoding="utf-8",
    )

    run = orchestrator.execute_analysis(repo)
    assert any(d.rule_id == "DIAG-DEP-002" and "requests" in d.title for d in run.diagnostics)


def test_compare_flags_config_differences_preventing_exact_reproduction(
    orchestrator: ForgeOrchestrator, validation_fixture_path: Path
) -> None:
    r1 = orchestrator.execute_analysis(
        validation_fixture_path, config=AnalysisConfig(min_duplicate_lines=6)
    )
    r2 = orchestrator.execute_analysis(
        validation_fixture_path, config=AnalysisConfig(min_duplicate_lines=12)
    )
    cmp = orchestrator.compare_runs(r1.run_id, r2.run_id)
    assert cmp.same_fingerprint is True
    assert cmp.exact_reproduction_possible is False
    assert any(d.field == "config:min_duplicate_lines" for d in cmp.environmental_differences)


def test_delete_run_cascades_sqlite_child_rows(
    store: ForgeStore, orchestrator: ForgeOrchestrator, validation_fixture_path: Path
) -> None:
    run = orchestrator.execute_analysis(validation_fixture_path)
    before = store.query_indexed_counts(run.run_id)
    assert before["diagnostics"] > 0
    assert before["security"] > 0
    assert before["operations"] > 0

    assert store.delete_run(run.run_id) is True
    after = store.query_indexed_counts(run.run_id)
    assert after == {"diagnostics": 0, "security": 0, "operations": 0}


def test_spa_and_api_404_routing(api_client: TestClient) -> None:
    root_resp = api_client.get("/")
    assert root_resp.status_code == 200
    assert "PROJECT FORGE" in root_resp.text

    missing_api = api_client.get("/api/does_not_exist")
    assert missing_api.status_code == 404
