"""SQLite persistence store for PROJECT FORGE runs, findings, tests, metrics, and settings."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from forge.config import ManualBaselineConfig
from forge.logging_config import get_logger
from forge.models import AdvisoryRecord, RunRecord, RunSummary, Severity

logger = get_logger("storage")

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    repo_path TEXT NOT NULL,
    repo_name TEXT NOT NULL,
    project_fingerprint TEXT NOT NULL,
    reproduced_from_run_id TEXT,
    total_files INTEGER NOT NULL DEFAULT 0,
    diagnostic_count INTEGER NOT NULL DEFAULT 0,
    security_count INTEGER NOT NULL DEFAULT 0,
    tests_executed INTEGER NOT NULL DEFAULT 0,
    tests_passed INTEGER NOT NULL DEFAULT 0,
    tests_failed INTEGER NOT NULL DEFAULT 0,
    tests_errors INTEGER NOT NULL DEFAULT 0,
    actual_duration_ms REAL NOT NULL DEFAULT 0.0,
    estimated_saved_minutes REAL NOT NULL DEFAULT 0.0,
    health_score INTEGER NOT NULL DEFAULT 100,
    health_grade TEXT NOT NULL DEFAULT 'A+',
    payload_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_repo_path ON runs(repo_path);
CREATE INDEX IF NOT EXISTS idx_runs_fingerprint ON runs(project_fingerprint);

CREATE TABLE IF NOT EXISTS diagnostic_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    evidence_status TEXT NOT NULL,
    file_path TEXT NOT NULL,
    line_number INTEGER,
    title TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_diag_run_id ON diagnostic_findings(run_id);

CREATE TABLE IF NOT EXISTS security_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    classification TEXT NOT NULL,
    cwe TEXT,
    file_path TEXT NOT NULL,
    line_number INTEGER,
    title TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sec_run_id ON security_findings(run_id);

CREATE TABLE IF NOT EXISTS operations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    files_examined INTEGER NOT NULL DEFAULT 0,
    findings_produced INTEGER NOT NULL DEFAULT 0,
    tests_executed INTEGER NOT NULL DEFAULT 0,
    results_generated INTEGER NOT NULL DEFAULT 0,
    manual_baseline_minutes REAL NOT NULL DEFAULT 0.0,
    estimated_saved_minutes REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ops_run_id ON operations(run_id);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS advisories (
    advisory_id TEXT NOT NULL,
    ecosystem TEXT NOT NULL,
    package_name TEXT NOT NULL,
    fixed_version TEXT NOT NULL,
    severity TEXT NOT NULL,
    summary TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'osv_import',
    imported_at TEXT NOT NULL,
    PRIMARY KEY (advisory_id, ecosystem, package_name)
);

CREATE INDEX IF NOT EXISTS idx_advisories_pkg ON advisories(ecosystem, package_name);
"""


class ForgeStore:
    """Thread-safe SQLite repository for PROJECT FORGE artifacts and history."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            # Seamless v1.0 -> v2.0 schema upgrade for existing databases
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(runs)").fetchall()
            }
            if "health_score" not in cols:
                conn.execute("ALTER TABLE runs ADD COLUMN health_score INTEGER NOT NULL DEFAULT 100")
            if "health_grade" not in cols:
                conn.execute("ALTER TABLE runs ADD COLUMN health_grade TEXT NOT NULL DEFAULT 'A+'")
        logger.debug("Initialized SQLite database at %s", self.db_path)

    def save_run(self, run: RunRecord) -> None:
        """Persist or replace a complete RunRecord and its indexed child rows."""
        payload = run.model_dump_json()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (
                    run_id, created_at, completed_at, status, repo_path, repo_name,
                    project_fingerprint, reproduced_from_run_id, total_files,
                    diagnostic_count, security_count, tests_executed, tests_passed,
                    tests_failed, tests_errors, actual_duration_ms,
                    estimated_saved_minutes, health_score, health_grade, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.created_at,
                    run.completed_at,
                    run.status,
                    run.repo_path,
                    run.repo_name,
                    run.project_fingerprint,
                    run.reproduced_from_run_id,
                    run.inventory.total_files,
                    len(run.diagnostics),
                    len(run.security_findings),
                    1 if run.test_result.executed else 0,
                    run.test_result.passed,
                    run.test_result.failed,
                    run.test_result.errors,
                    run.time_savings.total_actual_ms,
                    run.time_savings.estimated_time_saved_minutes,
                    run.health_score.score,
                    run.health_score.grade,
                    payload,
                ),
            )

            conn.execute("DELETE FROM diagnostic_findings WHERE run_id = ?", (run.run_id,))
            conn.executemany(
                """
                INSERT INTO diagnostic_findings (
                    run_id, finding_id, rule_id, category, severity,
                    evidence_status, file_path, line_number, title
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run.run_id,
                        d.finding_id,
                        d.rule_id,
                        d.category,
                        d.severity.value,
                        d.evidence_status,
                        d.file_path,
                        d.line_number,
                        d.title,
                    )
                    for d in run.diagnostics
                ],
            )

            conn.execute("DELETE FROM security_findings WHERE run_id = ?", (run.run_id,))
            conn.executemany(
                """
                INSERT INTO security_findings (
                    run_id, finding_id, rule_id, category, severity,
                    classification, cwe, file_path, line_number, title
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run.run_id,
                        s.finding_id,
                        s.rule_id,
                        s.category,
                        s.severity.value,
                        s.classification,
                        s.cwe,
                        s.file_path,
                        s.line_number,
                        s.title,
                    )
                    for s in run.security_findings
                ],
            )

            conn.execute("DELETE FROM operations WHERE run_id = ?", (run.run_id,))
            conn.executemany(
                """
                INSERT INTO operations (
                    run_id, operation_name, started_at, completed_at, duration_ms,
                    files_examined, findings_produced, tests_executed, results_generated,
                    manual_baseline_minutes, estimated_saved_minutes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run.run_id,
                        op.operation_name,
                        op.started_at,
                        op.completed_at,
                        op.duration_ms,
                        op.files_examined,
                        op.findings_produced,
                        op.tests_executed,
                        op.results_generated,
                        op.manual_baseline_minutes,
                        op.estimated_saved_minutes,
                    )
                    for op in run.time_savings.operations
                ],
            )

    def get_run(self, run_id: str) -> RunRecord | None:
        """Retrieve a full RunRecord by run_id."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if row is None:
                return None
            return RunRecord.model_validate_json(row["payload_json"])

    def list_runs(
        self, repo_path: str | None = None, limit: int = 100
    ) -> list[RunSummary]:
        """List persisted runs ordered newest first."""
        with self._connect() as conn:
            if repo_path:
                rows = conn.execute(
                    """
                    SELECT run_id, created_at, completed_at, status, repo_path, repo_name,
                           project_fingerprint, reproduced_from_run_id, total_files,
                           diagnostic_count, security_count, tests_executed, tests_passed,
                           tests_failed, tests_errors, actual_duration_ms, estimated_saved_minutes,
                           health_score, health_grade
                    FROM runs
                    WHERE repo_path = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (repo_path, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT run_id, created_at, completed_at, status, repo_path, repo_name,
                           project_fingerprint, reproduced_from_run_id, total_files,
                           diagnostic_count, security_count, tests_executed, tests_passed,
                           tests_failed, tests_errors, actual_duration_ms, estimated_saved_minutes,
                           health_score, health_grade
                    FROM runs
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [
                RunSummary(
                    run_id=r["run_id"],
                    created_at=r["created_at"],
                    completed_at=r["completed_at"],
                    status=r["status"],
                    repo_path=r["repo_path"],
                    repo_name=r["repo_name"],
                    project_fingerprint=r["project_fingerprint"],
                    reproduced_from_run_id=r["reproduced_from_run_id"],
                    total_files=r["total_files"],
                    diagnostic_count=r["diagnostic_count"],
                    security_count=r["security_count"],
                    tests_executed=bool(r["tests_executed"]),
                    tests_passed=r["tests_passed"],
                    tests_failed=r["tests_failed"],
                    tests_errors=r["tests_errors"],
                    actual_duration_ms=r["actual_duration_ms"],
                    estimated_saved_minutes=r["estimated_saved_minutes"],
                    health_score=int(r["health_score"]),
                    health_grade=str(r["health_grade"]),
                )
                for r in rows
            ]

    def delete_run(self, run_id: str) -> bool:
        """Delete a persisted run and cascade delete its child records."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
            return cursor.rowcount > 0

    def upsert_advisories(self, advisories: list[AdvisoryRecord], imported_at: str) -> int:
        """Persist imported OSV vulnerability advisories into SQLite."""
        if not advisories:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO advisories (
                    advisory_id, ecosystem, package_name, fixed_version,
                    severity, summary, source, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        a.advisory_id,
                        a.ecosystem.lower(),
                        a.package_name.lower(),
                        a.fixed_version,
                        a.severity.value,
                        a.summary,
                        a.source,
                        imported_at,
                    )
                    for a in advisories
                ],
            )
        return len(advisories)

    def list_advisories(self, ecosystem: str | None = None) -> list[AdvisoryRecord]:
        """List all custom imported OSV advisories stored in SQLite."""
        with self._connect() as conn:
            if ecosystem:
                rows = conn.execute(
                    """
                    SELECT advisory_id, ecosystem, package_name, fixed_version, severity, summary, source
                    FROM advisories WHERE ecosystem = ? ORDER BY ecosystem, package_name, advisory_id
                    """,
                    (ecosystem.lower(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT advisory_id, ecosystem, package_name, fixed_version, severity, summary, source
                    FROM advisories ORDER BY ecosystem, package_name, advisory_id
                    """
                ).fetchall()
            return [
                AdvisoryRecord(
                    advisory_id=r["advisory_id"],
                    ecosystem=r["ecosystem"],
                    package_name=r["package_name"],
                    fixed_version=r["fixed_version"],
                    severity=Severity(r["severity"]),
                    summary=r["summary"],
                    source=r["source"],
                )
                for r in rows
            ]

    def clear_advisories(self) -> int:
        """Delete all custom imported advisories."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM advisories")
            return cursor.rowcount

    def get_baseline_config(self) -> ManualBaselineConfig:
        """Retrieve user-configured manual baseline settings, or defaults."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM settings WHERE key = 'manual_baseline'"
            ).fetchone()
            if row is None:
                return ManualBaselineConfig()
            return ManualBaselineConfig.model_validate_json(row["value_json"])

    def save_baseline_config(self, config: ManualBaselineConfig, updated_at: str) -> None:
        """Persist user-configured manual baseline settings."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO settings (key, value_json, updated_at)
                VALUES ('manual_baseline', ?, ?)
                """,
                (config.model_dump_json(), updated_at),
            )

    def get_aggregate_stats(self) -> dict[str, float | int]:
        """Compute aggregate engineering time-savings stats across all persisted runs."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_runs,
                    COUNT(DISTINCT repo_path) AS distinct_repos,
                    COALESCE(SUM(diagnostic_count), 0) AS total_diagnostics,
                    COALESCE(SUM(security_count), 0) AS total_security_findings,
                    COALESCE(SUM(actual_duration_ms), 0.0) AS total_actual_ms,
                    COALESCE(SUM(estimated_saved_minutes), 0.0) AS total_saved_minutes
                FROM runs
                """
            ).fetchone()
            return {
                "total_runs": int(row["total_runs"]),
                "distinct_repos": int(row["distinct_repos"]),
                "total_diagnostics": int(row["total_diagnostics"]),
                "total_security_findings": int(row["total_security_findings"]),
                "total_actual_ms": round(float(row["total_actual_ms"]), 2),
                "total_saved_minutes": round(float(row["total_saved_minutes"]), 2),
            }

    def query_indexed_counts(self, run_id: str) -> dict[str, int]:
        """Return row counts from normalized child tables for integrity verification."""
        with self._connect() as conn:
            diag = conn.execute(
                "SELECT COUNT(*) FROM diagnostic_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            sec = conn.execute(
                "SELECT COUNT(*) FROM security_findings WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            ops = conn.execute(
                "SELECT COUNT(*) FROM operations WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
            return {"diagnostics": int(diag), "security": int(sec), "operations": int(ops)}
