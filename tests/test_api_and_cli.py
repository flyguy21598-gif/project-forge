"""FastAPI REST API integration tests and CLI end-to-end tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient


def test_api_full_lifecycle(
    api_client: TestClient, validation_fixture_path: Path
) -> None:
    # 1. Health check
    h = api_client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert len(body["presets"]) >= 1

    # 2. Filesystem browse
    b = api_client.get("/api/filesystem/browse", params={"path": str(validation_fixture_path)})
    assert b.status_code == 200
    assert any(d["name"] == "src" for d in b.json()["directories"])

    # 3. Invalid repo path returns 404
    bad = api_client.post("/api/runs", json={"repo_path": "/nonexistent/path/forge_xyz"})
    assert bad.status_code == 404

    # 4. Start valid inspection
    start = api_client.post("/api/runs", json={"repo_path": str(validation_fixture_path)})
    assert start.status_code == 200
    run = start.json()
    run_id = run["run_id"]
    assert len(run["diagnostics"]) >= 10
    assert len(run["security_findings"]) >= 10
    assert run["test_result"]["executed"] is False

    # 5. Executing tests without confirmation must return 400
    blocked = api_client.post(
        f"/api/runs/{run_id}/tests",
        json={"user_confirmed_test_execution": False},
    )
    assert blocked.status_code == 400

    # 6. Executing tests WITH explicit confirmation runs pytest
    executed = api_client.post(
        f"/api/runs/{run_id}/tests",
        json={"user_confirmed_test_execution": True, "timeout_seconds": 60},
    )
    assert executed.status_code == 200
    assert executed.json()["test_result"]["executed"] is True
    assert executed.json()["test_result"]["passed"] == 3
    assert executed.json()["test_result"]["failed"] == 3

    # 7. Update manual baseline
    baseline_resp = api_client.put(
        f"/api/runs/{run_id}/baseline",
        json={
            "manual_baseline": {
                "repository_inventory_base_min": 18.0,
                "repository_inventory_per_10_files_min": 1.5,
                "code_diagnostics_base_min": 20.0,
                "code_diagnostics_per_10_files_min": 2.5,
                "security_inspection_base_min": 15.0,
                "security_inspection_per_10_files_min": 1.5,
                "test_lab_base_min": 10.0,
                "documentation_generation_base_min": 20.0,
                "reproducibility_export_base_min": 5.0,
            },
            "save_as_default": True,
        },
    )
    assert baseline_resp.status_code == 200
    assert baseline_resp.json()["time_savings"]["total_manual_baseline_minutes"] > 80.0

    # 8. Reports and exports
    rep_md = api_client.get(f"/api/runs/{run_id}/reports/ENGINEERING_SUMMARY.md")
    assert rep_md.status_code == 200
    assert "Engineering Summary" in rep_md.text

    exp_json = api_client.get(f"/api/runs/{run_id}/export/json")
    assert exp_json.status_code == 200
    assert exp_json.json()["run_id"] == run_id

    exp_csv = api_client.get(f"/api/runs/{run_id}/export/csv", params={"dataset": "diagnostics"})
    assert exp_csv.status_code == 200
    assert "finding_id" in exp_csv.text

    bad_csv = api_client.get(f"/api/runs/{run_id}/export/csv", params={"dataset": "invalid_ds"})
    assert bad_csv.status_code == 400

    # 9. Reproduce & Compare
    repro = api_client.post(f"/api/runs/{run_id}/reproduce", json={})
    assert repro.status_code == 200
    repro_id = repro.json()["run_id"]
    assert repro_id != run_id

    cmp = api_client.get(
        "/api/compare", params={"base_run_id": run_id, "target_run_id": repro_id}
    )
    assert cmp.status_code == 200
    assert cmp.json()["same_fingerprint"] is True

    # 10. List & Delete
    listed = api_client.get("/api/runs")
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    deleted = api_client.delete(f"/api/runs/{repro_id}")
    assert deleted.status_code == 200
    assert api_client.get(f"/api/runs/{repro_id}").status_code == 404


def test_cli_inspect_list_reproduce_compare_export(
    tmp_path: Path, validation_fixture_path: Path
) -> None:
    db_file = tmp_path / "cli_forge.db"
    out_dir = tmp_path / "cli_outputs"

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_file),
            "inspect",
            str(validation_fixture_path),
            "--run-tests",
            "--confirm-test-execution",
            "--output-dir",
            str(out_dir),
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    run_id = data["run_id"]
    assert (out_dir / "README.md").is_file()
    assert (out_dir / "ENGINEERING_SUMMARY.md").is_file()
    assert (out_dir / f"{run_id}.json").is_file()
    assert (out_dir / f"{run_id}_diagnostics.csv").is_file()

    # List command
    listed = subprocess.run(
        [sys.executable, "-m", "forge", "--db", str(db_file), "list"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert listed.returncode == 0
    assert run_id in listed.stdout

    # Reproduce command
    repro = subprocess.run(
        [sys.executable, "-m", "forge", "--db", str(db_file), "reproduce", run_id],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert repro.returncode == 0
    assert "Reproduced" in repro.stdout

    # Export CSV command
    exp = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_file),
            "export",
            run_id,
            "--format",
            "csv",
            "--dataset",
            "security",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert exp.returncode == 0
    assert "SEC-DEP-001" in exp.stdout

    # Export SARIF 2.1.0 command
    sarif_file = tmp_path / "out.sarif"
    exp_sarif = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_file),
            "export",
            run_id,
            "--format",
            "sarif",
            "--out",
            str(sarif_file),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert exp_sarif.returncode == 0
    sarif_data = json.loads(sarif_file.read_text(encoding="utf-8"))
    assert sarif_data["version"] == "2.1.0"
    assert len(sarif_data["runs"]) == 1
    assert len(sarif_data["runs"][0]["results"]) >= 20

    # CI --fail-on gate returns exit code 2 when critical findings exist
    gate_fail = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_file),
            "inspect",
            str(validation_fixture_path),
            "--fail-on",
            "critical",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert gate_fail.returncode == 2
    assert "CI Gate Failed" in gate_fail.stderr

    # CI --fail-on gate returns exit code 0 on a clean repo
    clean_repo = tmp_path / "clean_repo"
    clean_repo.mkdir()
    (clean_repo / "hello.py").write_text("def greet(name: str) -> str:\n    return f'Hello, {name}'\n", encoding="utf-8")
    gate_pass = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_file),
            "inspect",
            str(clean_repo),
            "--fail-on",
            "high",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert gate_pass.returncode == 0


def test_api_sarif_export_endpoint(
    api_client: TestClient, validation_fixture_path: Path
) -> None:
    start = api_client.post("/api/runs", json={"repo_path": str(validation_fixture_path)})
    assert start.status_code == 200
    run_id = start.json()["run_id"]

    sarif_resp = api_client.get(f"/api/runs/{run_id}/export/sarif")
    assert sarif_resp.status_code == 200
    sarif_body = sarif_resp.json()
    assert sarif_body["version"] == "2.1.0"
    assert sarif_body["runs"][0]["tool"]["driver"]["name"] == "PROJECT FORGE"
    assert len(sarif_body["runs"][0]["results"]) >= 20

