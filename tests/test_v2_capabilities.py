"""Comprehensive v2.0.0 test suite: OSV importer, JS/TS diagnostics, JS/Go test parsers, PR Markdown, and Health Badge."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from forge.analyzers.diagnostics import run_code_diagnostics
from forge.analyzers.repository import analyze_repository
from forge.analyzers.security import parse_osv_json_payload
from forge.config import AnalysisConfig
from forge.engine.orchestrator import ForgeOrchestrator
from forge.storage.sqlite_store import ForgeStore
from forge.testing.lab import (
    execute_test_suite,
    parse_go_test_json,
    parse_vitest_or_jest_json,
)


SAMPLE_OSV_RECORD = {
    "id": "GHSA-demo-9999-test",
    "aliases": ["CVE-2026-99999"],
    "summary": "Demo custom OSV vulnerability in acme-widget < 2.5.0",
    "database_specific": {"severity": "CRITICAL"},
    "affected": [
        {
            "package": {"ecosystem": "PyPI", "name": "acme-widget"},
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [{"introduced": "0"}, {"fixed": "2.5.0"}],
                }
            ],
        }
    ],
}


def test_osv_advisory_importer_end_to_end(
    tmp_path: Path, store: ForgeStore, orchestrator: ForgeOrchestrator
) -> None:
    parsed = parse_osv_json_payload(SAMPLE_OSV_RECORD)
    assert len(parsed) == 1
    assert parsed[0].advisory_id == "CVE-2026-99999"
    assert parsed[0].ecosystem == "python"
    assert parsed[0].package_name == "acme-widget"
    assert parsed[0].fixed_version == "2.5.0"

    # Import into SQLite and inspect a repo pinning acme-widget==2.1.0
    inserted = store.upsert_advisories(parsed, "2026-12-25T00:00:00Z")
    assert inserted == 1

    repo = tmp_path / "osv_target_repo"
    repo.mkdir()
    (repo / "requirements.txt").write_text("acme-widget==2.1.0\n", encoding="utf-8")

    run = orchestrator.execute_analysis(repo)
    assert any(
        s.rule_id == "SEC-DEP-001" and "CVE-2026-99999" in s.title
        for s in run.security_findings
    )

    # Verify CLI `forge advisories import / list / clear`
    osv_file = tmp_path / "custom_osv.json"
    osv_file.write_text(json.dumps(SAMPLE_OSV_RECORD), encoding="utf-8")
    cli_db = tmp_path / "cli_adv.db"

    imp = subprocess.run(
        [sys.executable, "-m", "forge", "--db", str(cli_db), "advisories", "import", str(osv_file)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert imp.returncode == 0
    assert "Imported 1" in imp.stdout

    lst = subprocess.run(
        [sys.executable, "-m", "forge", "--db", str(cli_db), "advisories", "list"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert lst.returncode == 0
    assert "CVE-2026-99999" in lst.stdout

    clr = subprocess.run(
        [sys.executable, "-m", "forge", "--db", str(cli_db), "advisories", "clear"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert clr.returncode == 0
    assert "Cleared 1" in clr.stdout


def test_js_ts_diagnostics_detects_planted_frontend_defects(tmp_path: Path) -> None:
    repo = tmp_path / "ts_fixture"
    (repo / "src").mkdir(parents=True)
    (repo / "package.json").write_text(
        json.dumps({"name": "ts-demo", "dependencies": {"react": "^19.0.0"}}),
        encoding="utf-8",
    )
    (repo / "src" / "helper.ts").write_text(
        "export const formatLabel = (v: string) => v.trim();\n",
        encoding="utf-8",
    )
    (repo / "src" / "broken.ts").write_text(
        """import { formatLabel, unusedHelper } from './helper';
import { missing } from './does_not_exist_module';
import axios from 'axios';

export function renderCard(input: string): string {
  debugger;
  try {
    return formatLabel(input) + String(missing) + String(axios);
  } catch (e) {}
  return '';
}
""",
        encoding="utf-8",
    )

    cfg = AnalysisConfig()
    inv, tc = analyze_repository(repo, cfg)
    findings = run_code_diagnostics(inv, tc, cfg)
    rules = {f.rule_id for f in findings}

    assert "DIAG-JS-IMPORT-001" in rules  # broken relative import ./does_not_exist_module
    assert "DIAG-JS-DEP-001" in rules  # undeclared npm dependency axios
    assert "DIAG-JS-ERR-001" in rules  # empty catch (e) {}
    assert "DIAG-JS-RUNTIME-001" in rules  # leftover debugger;
    assert "DIAG-JS-DEAD-001" in rules  # unusedHelper import


def test_node_test_live_execution_and_structured_parsers(tmp_path: Path) -> None:
    # 1. Real Node.js `node --test` execution with passing and failing cases
    js_repo = tmp_path / "node_repo"
    (js_repo / "tests").mkdir(parents=True)
    (js_repo / "package.json").write_text(json.dumps({"name": "node-demo"}), encoding="utf-8")
    (js_repo / "tests" / "math.test.mjs").write_text(
        """import test from 'node:test';
import assert from 'node:assert/strict';

test('adds numbers correctly', () => {
  assert.equal(2 + 2, 4);
});

test('deliberate assertion failure', () => {
  assert.equal(2 + 2, 99);
});
""",
        encoding="utf-8",
    )
    cfg = AnalysisConfig(run_tests=True, user_confirmed_test_execution=True)
    inv, tc = analyze_repository(js_repo, cfg)
    res = execute_test_suite(js_repo, inv, tc, cfg)

    assert res.executed is True
    assert res.framework_used == "node:test"
    assert res.passed == 1
    assert res.failed == 1
    assert res.total_run == 2

    # 2. Vitest / Jest JSON parser unit verification
    vitest_sample = json.dumps(
        {
            "testResults": [
                {
                    "name": "src/calc.test.ts",
                    "assertionResults": [
                        {"title": "adds", "fullName": "calc adds", "status": "passed", "duration": 2.4, "failureMessages": []},
                        {"title": "divides", "fullName": "calc divides", "status": "failed", "duration": 4.1, "failureMessages": ["AssertionError: expected 2 to equal 5"]},
                    ],
                }
            ]
        }
    )
    v_cases = parse_vitest_or_jest_json(vitest_sample)
    assert len(v_cases) == 2
    assert v_cases[0].status == "passed"
    assert v_cases[1].status == "failed"
    assert v_cases[1].failure_category == "assertion_failure"

    # 3. Go `go test -json` parser unit verification
    go_json = "\n".join(
        [
            json.dumps({"Action": "run", "Package": "demo/pkg", "Test": "TestAdd"}),
            json.dumps({"Action": "pass", "Package": "demo/pkg", "Test": "TestAdd", "Elapsed": 0.01}),
            json.dumps({"Action": "run", "Package": "demo/pkg", "Test": "TestSub"}),
            json.dumps({"Action": "output", "Package": "demo/pkg", "Test": "TestSub", "Output": "calc_test.go:14: expected 3 got 5\n"}),
            json.dumps({"Action": "fail", "Package": "demo/pkg", "Test": "TestSub", "Elapsed": 0.02}),
        ]
    )
    g_cases = parse_go_test_json(go_json)
    assert len(g_cases) == 2
    assert g_cases[0].status == "passed"
    assert g_cases[1].status == "failed"


def test_health_badge_svg_pr_markdown_and_advisories_api(
    api_client: TestClient, validation_fixture_path: Path, tmp_path: Path
) -> None:
    # 1. Advisories API import + list + clear
    r_imp = api_client.post("/api/advisories/import", json=SAMPLE_OSV_RECORD)
    assert r_imp.status_code == 200
    assert r_imp.json()["imported"] == 1

    r_list = api_client.get("/api/advisories")
    assert r_list.status_code == 200
    assert r_list.json()["builtin_count"] >= 25
    assert r_list.json()["custom_count"] == 1

    # 2. Run inspection -> verify health_score & SVG badge endpoint
    r1 = api_client.post("/api/runs", json={"repo_path": str(validation_fixture_path)}).json()
    assert 0 <= r1["health_score"]["score"] <= 100
    assert r1["health_score"]["grade"] in {"A+", "A", "A-", "B+", "B", "C", "D", "F"}
    assert len(r1["health_score"]["components"]) >= 1

    badge = api_client.get(f"/api/runs/{r1['run_id']}/badge.svg")
    assert badge.status_code == 200
    assert "<svg" in badge.text
    assert "PROJECT FORGE" in badge.text

    # 3. Compare Markdown endpoint + CLI --markdown-summary
    r2 = api_client.post(f"/api/runs/{r1['run_id']}/reproduce", json={}).json()
    md = api_client.get(
        "/api/compare/markdown",
        params={"base_run_id": r1["run_id"], "target_run_id": r2["run_id"]},
    )
    assert md.status_code == 200
    assert "## PROJECT FORGE — Run Verification Summary" in md.text
    assert "| Code Diagnostics |" in md.text

    r_del = api_client.delete("/api/advisories")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] == 1
