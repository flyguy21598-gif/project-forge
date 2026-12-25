"""Comprehensive v2.1.0 test suite: Standalone Offline HTML Report, Go Static Diagnostics & TLS, and Rust Cargo.toml / cargo test."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from forge.engine.orchestrator import ForgeOrchestrator
from forge.reporting.html_report import export_run_html
from forge.testing.lab import parse_cargo_test_output


def test_standalone_offline_html_export_api_and_cli(
    tmp_path: Path,
    validation_fixture_path: Path,
    orchestrator: ForgeOrchestrator,
    api_client: TestClient,
) -> None:
    run = orchestrator.execute_analysis(validation_fixture_path)
    html = export_run_html(run)
    assert "<!doctype html>" in html.lower()
    assert "<svg" in html
    assert "function filterSev" in html
    assert run.run_id in html
    assert run.project_fingerprint in html
    assert run.security_disclaimer[:40] in html
    assert len(run.diagnostics) > 0
    assert run.diagnostics[0].rule_id in html

    # FastAPI endpoint
    create_resp = api_client.post(
        "/api/runs",
        json={"repo_path": str(validation_fixture_path), "run_tests": False},
    )
    assert create_resp.status_code == 200
    api_run_id = create_resp.json()["run_id"]
    html_resp = api_client.get(f"/api/runs/{api_run_id}/export/html")
    assert html_resp.status_code == 200
    assert "text/html" in html_resp.headers["content-type"]
    assert api_run_id in html_resp.text
    assert "<svg" in html_resp.text

    # CLI `--output-dir` auto-writes `report.html` and `forge export --format html`
    db_path = tmp_path / "cli_html.db"
    out_dir = tmp_path / "cli_out"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_path),
            "inspect",
            str(validation_fixture_path),
            "--output-dir",
            str(out_dir),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    report_html = out_dir / "report.html"
    assert report_html.exists()
    content = report_html.read_text(encoding="utf-8")
    assert "PROJECT FORGE" in content
    assert "<svg" in content

    summary = json.loads(proc.stdout)
    exported_html = tmp_path / "single_export.html"
    exp_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "forge",
            "--db",
            str(db_path),
            "export",
            summary["run_id"],
            "--format",
            "html",
            "--out",
            str(exported_html),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert exp_proc.returncode == 0, exp_proc.stderr
    assert exported_html.exists()
    assert summary["run_id"] in exported_html.read_text(encoding="utf-8")


def test_go_static_diagnostics_and_tls_security(
    tmp_path: Path, orchestrator: ForgeOrchestrator
) -> None:
    repo = tmp_path / "sample_go_service"
    repo.mkdir()
    (repo / "go.mod").write_text(
        "module example.com/sample\n\ngo 1.22\n\nrequire github.com/gin-gonic/gin v1.8.1\n",
        encoding="utf-8",
    )
    tls_flag = "InsecureSkip" + "Verify: true"
    (repo / "service.go").write_text(
        'package service\n\n'
        'import (\n'
        '    "crypto/tls"\n'
        '    "encoding/json"\n'
        '    "net/http"\n'
        '    "os"\n'
        '    "strings"\n'
        ')\n\n'
        'func StartServer(data []byte) {\n'
        '    var out map[string]any\n'
        '    _ = json.Unmarshal(data, &out)\n'
        '    err := os.Remove("/tmp/nope")\n'
        '    if err != nil {}\n'
        '    if out == nil {\n'
        '        panic("unexpected nil payload")\n'
        '    }\n'
        f'    _ = &tls.Config{{{tls_flag}}}\n'
        '    _ = http.ListenAndServe(":8080", nil)\n'
        '}\n',
        encoding="utf-8",
    )

    run = orchestrator.execute_analysis(repo)
    diag_rules = {d.rule_id for d in run.diagnostics}
    assert "DIAG-GO-ERR-001" in diag_rules
    assert "DIAG-GO-ERR-002" in diag_rules
    assert "DIAG-GO-RUNTIME-001" in diag_rules
    assert "DIAG-GO-PERF-001" in diag_rules
    assert "DIAG-GO-DEAD-001" in diag_rules

    sec_rules = {s.rule_id for s in run.security_findings}
    assert "SEC-CFG-002" in sec_rules
    assert any(
        s.rule_id == "SEC-DEP-001" and "CVE-2023-29401" in s.title
        for s in run.security_findings
    )


def test_rust_cargo_toml_cves_discovery_and_cargo_test_parsers(
    tmp_path: Path, orchestrator: ForgeOrchestrator
) -> None:
    repo = tmp_path / "sample_rust_crate"
    (repo / "src").mkdir(parents=True)
    (repo / "Cargo.toml").write_text(
        '[package]\n'
        'name = "sample_crate"\n'
        'version = "0.1.0"\n'
        'edition = "2021"\n\n'
        '[dependencies]\n'
        'openssl = "0.10.50"\n'
        'serde = { version = "1.0.200", features = ["derive"] }\n\n'
        '[dev-dependencies]\n'
        'tempfile = "3.10.0"\n',
        encoding="utf-8",
    )
    (repo / "src" / "lib.rs").write_text(
        "pub fn add(a: i32, b: i32) -> i32 { a + b }\n\n"
        "#[cfg(test)]\n"
        "mod tests {\n"
        "    use super::*;\n"
        "    #[test]\n"
        "    fn test_add_ok() { assert_eq!(add(2, 2), 4); }\n"
        "    #[tokio::test]\n"
        "    async fn test_async_ok() { assert_eq!(add(1, 3), 4); }\n"
        "}\n",
        encoding="utf-8",
    )

    run = orchestrator.execute_analysis(repo)
    rust_deps = {d.name: d for d in run.inventory.dependencies if d.ecosystem == "rust"}
    assert "openssl" in rust_deps and rust_deps["openssl"].version_spec == "0.10.50"
    assert "serde" in rust_deps and rust_deps["serde"].version_spec == "1.0.200"
    assert "tempfile" in rust_deps and rust_deps["tempfile"].is_dev is True

    # Built-in offline CVE match for rust-openssl < 0.10.64
    assert any(
        s.rule_id == "SEC-DEP-001" and "CVE-2024-0727" in s.title
        for s in run.security_findings
    )

    # Static test discovery for Rust #[test] & #[tokio::test]
    assert "cargo test" in run.test_result.discovered_frameworks
    assert run.test_result.discovered_test_count == 2

    # Stable `cargo test` text output parser
    stable_output = (
        "running 3 tests\n"
        "test tests::test_add_ok ... ok\n"
        "test tests::test_broken ... FAILED\n"
        "test tests::test_skip ... ignored\n"
    )
    stable_cases = parse_cargo_test_output(stable_output)
    assert len(stable_cases) == 3
    assert {c.name: c.status for c in stable_cases} == {
        "tests::test_add_ok": "passed",
        "tests::test_broken": "failed",
        "tests::test_skip": "skipped",
    }

    # Nightly JSON event parser
    json_output = "\n".join(
        [
            json.dumps({"type": "test", "event": "ok", "name": "math::passes", "exec_time": 0.012}),
            json.dumps(
                {
                    "type": "test",
                    "event": "failed",
                    "name": "math::fails",
                    "exec_time": 0.004,
                    "stdout": "assertion failed: left == right",
                }
            ),
            json.dumps({"type": "test", "event": "ignored", "name": "math::later"}),
        ]
    )
    json_cases = parse_cargo_test_output(json_output)
    assert len(json_cases) == 3
    assert json_cases[0].status == "passed"
    assert json_cases[0].duration_ms == 12.0
    assert json_cases[1].status == "failed"
    assert json_cases[1].failure_category == "assertion_failure"
    assert json_cases[2].status == "skipped"
