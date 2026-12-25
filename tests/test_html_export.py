"""Offline HTML export checks using only synthetic persisted report data."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient

from forge.api.app import create_app
from forge.config import AnalysisConfig, AppSettings
from forge.models import (
    DiagnosticFinding,
    HealthScoreBreakdown,
    OperationRecord,
    RepositoryInventory,
    RunRecord,
    SecurityFinding,
    Severity,
    TestCaseResult as CaseResult,
    TestLabResult as LabResult,
    TimeSavingsReport,
    ToolEnvironment,
)
from forge.storage.sqlite_store import ForgeStore


def synthetic_run(executed: bool = True) -> RunRecord:
    """No repository inspection is needed to export an existing run."""
    common = dict(
        finding_id="fixture-id",
        rule_id="fixture-rule",
        category="fixture",
        severity=Severity.MEDIUM,
        file_path="src/<fixture>.py",
        line_number=12,
        title="Synthetic <finding> & summary",
        explanation="OMIT_EXPLANATION",
        evidence="OMIT_EVIDENCE",
        reproduction="OMIT_REPRODUCTION",
        suggested_fix="OMIT_SUGGESTION",
        verification_method="OMIT_VERIFICATION",
    )
    return RunRecord(
        run_id="fixture-run",
        repo_name="Synthetic <project> & report",
        repo_path="/synthetic/OMIT_TARGET_PATH",
        project_fingerprint="fixture",
        created_at="2026-01-01T00:00:00Z",
        completed_at="2026-01-01T00:00:01Z",
        status="completed_with_findings",
        config_snapshot=AnalysisConfig(run_tests=False),
        environment=ToolEnvironment(
            forge_version="2.0.0", python_version="fixture", platform="fixture",
            os_release="fixture", hostname="OMIT_HOST", working_directory="OMIT_WORKDIR",
        ),
        inventory=RepositoryInventory(
            repo_path="/synthetic/OMIT_TARGET_PATH", repo_name="fixture",
            project_fingerprint="fixture", total_files=1, total_source_files=1,
            total_lines=12, total_bytes=100,
        ),
        diagnostics=[DiagnosticFinding(**common, evidence_status="confirmed")],
        security_findings=[SecurityFinding(
            **common, classification="static_indicator", cwe="CWE-fixture", owasp="fixture-category",
        )],
        test_result=LabResult(
            executed=executed, total_run=1 if executed else 0,
            skipped=1 if executed else 0,
            stdout="OMIT_STDOUT", stderr="OMIT_STDERR",
            test_cases=[CaseResult(
                node_id="fixture-test", name="Synthetic <case>", file_path="tests/<fixture>.py",
                status="skipped", duration_ms=5, message="OMIT_TEST_MESSAGE",
                traceback="OMIT_TRACEBACK",
            )] if executed else [],
        ),
        time_savings=TimeSavingsReport(
            operations=[OperationRecord(
                operation_name="Synthetic <operation>", started_at="fixture",
                completed_at="fixture", duration_ms=500, files_examined=1,
                findings_produced=2, tests_executed=1, results_generated=1,
                manual_baseline_minutes=10, estimated_saved_minutes=9.9,
                baseline_formula="fixture baseline",
            )],
            total_actual_ms=500, total_manual_baseline_minutes=10,
            estimated_time_saved_minutes=9.9,
        ),
        health_score=HealthScoreBreakdown(score=83, grade="B & <grade>"),
    )


class OfflineInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: set[str] = set()
        self.text: list[str] = []
        self.external_or_event_attrs: list[tuple[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.add(tag)
        self.external_or_event_attrs.extend(
            (key, val) for key, val in attrs
            if key in {"href", "src", "srcset"} or key.startswith("on")
        )

    def handle_data(self, data: str) -> None:
        self.text.append(data)


def assert_offline_summary(html: str) -> None:
    assert html.lstrip().lower().startswith("<!doctype html>")
    parser = OfflineInspector()
    parser.feed(html)
    text = " ".join(parser.text)
    assert {"html", "svg", "table", "style"} <= parser.tags
    assert not ({"script", "iframe", "link", "finding", "project", "case", "operation", "grade"} & parser.tags)
    assert parser.external_or_event_attrs == []
    for expected in (
        "Synthetic <project> & report", "B & <grade>", "83/100",
        "Synthetic <finding> & summary", "src/<fixture>.py",
        "confirmed", "static_indicator", "CWE-fixture",
        "Synthetic <case>", "skipped", "Synthetic <operation>", "9.9", "estimated",
    ):
        assert expected.lower() in text.lower()
    assert "OMIT_" not in html


def test_persisted_html_cli_stdout_file_and_api_agree(tmp_path: Path) -> None:
    db_path = tmp_path / "synthetic.db"
    ForgeStore(db_path).save_run(synthetic_run())
    command = [sys.executable, "-m", "forge.cli", "--db", str(db_path),
               "export", "fixture-run", "--format", "html"]
    stdout = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    assert_offline_summary(stdout)
    report_path = tmp_path / "report.html"
    subprocess.run(command + ["--out", str(report_path)], capture_output=True, text=True, check=True)
    file_html = report_path.read_text(encoding="utf-8")
    assert_offline_summary(file_html)
    assert file_html.strip() == stdout.strip()
    app = create_app(settings=AppSettings(db_path=db_path, log_level="WARNING"))
    with TestClient(app) as client:
        response = client.get("/api/runs/fixture-run/export/html")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")
        assert response.headers["content-disposition"] == 'attachment; filename="fixture-run.html"'
        assert response.text == file_html
        assert client.get("/api/runs/missing/export/html").status_code == 404


def test_html_not_run_and_empty_sections(tmp_path: Path) -> None:
    db_path = tmp_path / "synthetic.db"
    run = synthetic_run(executed=False)
    run.diagnostics = []
    run.security_findings = []
    run.time_savings = TimeSavingsReport()
    ForgeStore(db_path).save_run(run)
    app = create_app(settings=AppSettings(db_path=db_path, log_level="WARNING"))
    with TestClient(app) as client:
        response = client.get("/api/runs/fixture-run/export/html")
        assert response.status_code == 200
        text = response.text.lower()
        for heading in ("diagnostic", "security", "test", "time savings"):
            assert heading in text
        assert "not run" in text
        assert "OMIT_" not in response.text
