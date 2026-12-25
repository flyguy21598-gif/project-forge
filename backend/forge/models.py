"""Core Pydantic data models for all PROJECT FORGE modules."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from forge.config import AnalysisConfig, ManualBaselineConfig


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


SEVERITY_ORDER: dict[str, int] = {
    Severity.CRITICAL.value: 0,
    Severity.HIGH.value: 1,
    Severity.MEDIUM.value: 2,
    Severity.LOW.value: 3,
    Severity.INFO.value: 4,
}


# ---------------------------------------------------------------------------
# MODULE A — Repository Intelligence
# ---------------------------------------------------------------------------


class FileRecord(BaseModel):
    path: str
    language: str
    lines: int
    size_bytes: int
    sha256: str
    is_test: bool = False
    is_config: bool = False
    is_binary: bool = False


class LanguageStat(BaseModel):
    language: str
    file_count: int
    line_count: int
    byte_count: int
    percentage: float


class FrameworkDetection(BaseModel):
    name: str
    category: str
    evidence_files: list[str] = Field(default_factory=list)
    confidence: str = "high"


class DependencyRecord(BaseModel):
    ecosystem: str
    name: str
    version_spec: str
    source_file: str
    is_dev: bool = False


class EntryPoint(BaseModel):
    path: str
    kind: str
    description: str


class MissingDocItem(BaseModel):
    name: str
    expected_path: str
    importance: str
    rationale: str


class SuspiciousFile(BaseModel):
    path: str
    reason: str
    size_bytes: int


class DuplicateOccurrence(BaseModel):
    file_path: str
    start_line: int
    end_line: int


class DuplicateBlock(BaseModel):
    fingerprint: str
    line_count: int
    occurrences: list[DuplicateOccurrence]
    snippet: str


class RepositoryInventory(BaseModel):
    repo_path: str
    repo_name: str
    project_fingerprint: str
    total_files: int
    total_source_files: int
    total_lines: int
    total_bytes: int
    languages: list[LanguageStat] = Field(default_factory=list)
    frameworks: list[FrameworkDetection] = Field(default_factory=list)
    dependencies: list[DependencyRecord] = Field(default_factory=list)
    config_files: list[str] = Field(default_factory=list)
    entry_points: list[EntryPoint] = Field(default_factory=list)
    missing_documentation: list[MissingDocItem] = Field(default_factory=list)
    suspicious_or_unused_files: list[SuspiciousFile] = Field(default_factory=list)
    duplicated_blocks: list[DuplicateBlock] = Field(default_factory=list)
    directory_tree: list[str] = Field(default_factory=list)
    files: list[FileRecord] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE B — Automated Code Diagnostics
# ---------------------------------------------------------------------------


class DiagnosticFinding(BaseModel):
    finding_id: str
    rule_id: str
    category: str
    severity: Severity
    evidence_status: str = Field(
        description="'confirmed' when directly proven by parser/resolver, or 'static_indicator' for heuristic patterns."
    )
    file_path: str
    line_number: int | None = None
    end_line: int | None = None
    title: str
    explanation: str
    evidence: str
    reproduction: str
    suggested_fix: str
    verification_method: str


# ---------------------------------------------------------------------------
# MODULE C — Automated Testing Laboratory
# ---------------------------------------------------------------------------


class TestCaseResult(BaseModel):
    node_id: str
    name: str
    file_path: str
    status: str  # passed, failed, error, skipped
    duration_ms: float = 0.0
    failure_category: str | None = None
    message: str = ""
    traceback: str = ""


class MissingTestRecommendation(BaseModel):
    source_file: str
    reason: str
    suggested_test_file: str
    untested_symbols: list[str] = Field(default_factory=list)


class TestLabResult(BaseModel):
    discovered_frameworks: list[str] = Field(default_factory=list)
    discovered_test_files: list[str] = Field(default_factory=list)
    discovered_test_count: int = 0
    execution_permitted: bool = False
    executed: bool = False
    execution_warning: str = (
        "Running repository tests executes arbitrary code from the target repository. "
        "Review the repository before granting explicit execution permission."
    )
    framework_used: str | None = None
    command: list[str] = Field(default_factory=list)
    return_code: int | None = None
    timed_out: bool = False
    timeout_seconds: int = 120
    duration_ms: float = 0.0
    total_run: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    test_cases: list[TestCaseResult] = Field(default_factory=list)
    failure_categories: dict[str, int] = Field(default_factory=dict)
    missing_test_recommendations: list[MissingTestRecommendation] = Field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    executed_at: str | None = None
    rerun_of_run_id: str | None = None
    selected_node_ids: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MODULE D — Security Inspection
# ---------------------------------------------------------------------------


class SecurityFinding(BaseModel):
    finding_id: str
    rule_id: str
    category: str
    severity: Severity
    classification: str = Field(
        description="'static_indicator', 'verified_configuration_defect', or 'advisory_match'."
    )
    cwe: str | None = None
    owasp: str | None = None
    file_path: str
    line_number: int | None = None
    title: str
    explanation: str
    evidence: str
    reproduction: str
    suggested_fix: str
    verification_method: str


class AdvisoryRecord(BaseModel):
    """Offline vulnerability advisory record (built-in or imported from OSV JSON)."""

    advisory_id: str
    ecosystem: str  # python, npm, go, rust
    package_name: str
    fixed_version: str
    severity: Severity = Severity.HIGH
    summary: str
    source: str = "osv_import"


class HealthScoreComponent(BaseModel):
    category: str
    deduction: float
    reason: str


class HealthScoreBreakdown(BaseModel):
    """Transparent, evidence-based 0-100 engineering health score and letter grade."""

    score: int = 100
    grade: str = "A+"
    components: list[HealthScoreComponent] = Field(default_factory=list)
    methodology: str = (
        "Starts at 100 and applies capped transparent deductions for confirmed syntax/config/import "
        "defects, security findings by severity, failing executed tests, code duplication, and missing core docs."
    )


# ---------------------------------------------------------------------------
# MODULE E — Engineering Time Savings
# ---------------------------------------------------------------------------


class OperationRecord(BaseModel):
    operation_name: str
    started_at: str
    completed_at: str
    duration_ms: float
    files_examined: int = 0
    findings_produced: int = 0
    tests_executed: int = 0
    results_generated: int = 0
    manual_baseline_minutes: float = 0.0
    estimated_saved_minutes: float = 0.0
    baseline_formula: str = ""


class TimeSavingsReport(BaseModel):
    operations: list[OperationRecord] = Field(default_factory=list)
    total_actual_ms: float = 0.0
    total_actual_minutes: float = 0.0
    total_manual_baseline_minutes: float = 0.0
    estimated_time_saved_minutes: float = 0.0
    baseline_config: ManualBaselineConfig = Field(default_factory=ManualBaselineConfig)
    methodology_note: str = (
        "Estimated time saved = documented manual baseline minutes − actual measured automated execution time. "
        "Actual times are wall-clock durations recorded per operation; manual baselines are transparent, "
        "user-adjustable estimates representing manual engineering effort for equivalent inspection tasks."
    )


# ---------------------------------------------------------------------------
# MODULE F & G — Reporting & Reproducibility
# ---------------------------------------------------------------------------


class GeneratedReport(BaseModel):
    filename: str
    title: str
    content: str
    sha256: str
    size_bytes: int
    generated_at: str


class ToolEnvironment(BaseModel):
    forge_version: str
    python_version: str
    platform: str
    os_release: str
    hostname: str
    working_directory: str
    tool_versions: dict[str, str] = Field(default_factory=dict)


class ExecutionLogEntry(BaseModel):
    timestamp: str
    level: str
    stage: str
    message: str


class RunSummary(BaseModel):
    """Lightweight summary of a persisted run for history tables."""

    run_id: str
    created_at: str
    completed_at: str
    status: str
    repo_path: str
    repo_name: str
    project_fingerprint: str
    reproduced_from_run_id: str | None = None
    total_files: int = 0
    diagnostic_count: int = 0
    security_count: int = 0
    tests_executed: bool = False
    tests_passed: int = 0
    tests_failed: int = 0
    tests_errors: int = 0
    actual_duration_ms: float = 0.0
    estimated_saved_minutes: float = 0.0
    health_score: int = 100
    health_grade: str = "A+"


class RunRecord(BaseModel):
    """Full persisted record of a PROJECT FORGE analysis run."""

    run_id: str
    created_at: str
    completed_at: str
    status: str  # completed, completed_with_findings, failed
    repo_path: str
    repo_name: str
    project_fingerprint: str
    reproduced_from_run_id: str | None = None
    config_snapshot: AnalysisConfig
    environment: ToolEnvironment
    inventory: RepositoryInventory
    diagnostics: list[DiagnosticFinding] = Field(default_factory=list)
    security_findings: list[SecurityFinding] = Field(default_factory=list)
    security_disclaimer: str = (
        "PROJECT FORGE performs static security inspection and local dependency advisory matching. "
        "It is NOT a complete penetration test and cannot guarantee the absence of vulnerabilities. "
        "All findings are labeled as static indicators, configuration defects, or advisory matches "
        "and require engineering verification."
    )
    test_result: TestLabResult
    time_savings: TimeSavingsReport
    health_score: HealthScoreBreakdown = Field(default_factory=HealthScoreBreakdown)
    reports: dict[str, GeneratedReport] = Field(default_factory=dict)
    report_checksums: dict[str, str] = Field(default_factory=dict)
    execution_log: list[ExecutionLogEntry] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Run Comparison & Verification
# ---------------------------------------------------------------------------


class EnvironmentDiff(BaseModel):
    field: str
    base_value: str
    target_value: str
    impact: str


class FindingDelta(BaseModel):
    resolved: list[dict[str, Any]] = Field(default_factory=list)
    persisting: list[dict[str, Any]] = Field(default_factory=list)
    newly_introduced: list[dict[str, Any]] = Field(default_factory=list)


class TestDelta(BaseModel):
    base_executed: bool
    target_executed: bool
    newly_passing: list[str] = Field(default_factory=list)
    newly_failing: list[str] = Field(default_factory=list)
    still_failing: list[str] = Field(default_factory=list)
    still_passing: list[str] = Field(default_factory=list)
    added_tests: list[str] = Field(default_factory=list)
    removed_tests: list[str] = Field(default_factory=list)
    summary_base: dict[str, int] = Field(default_factory=dict)
    summary_target: dict[str, int] = Field(default_factory=dict)


class RunComparison(BaseModel):
    base_run_id: str
    target_run_id: str
    base_repo_path: str
    target_repo_path: str
    same_repository: bool
    same_fingerprint: bool
    base_fingerprint: str
    target_fingerprint: str
    exact_reproduction_possible: bool
    environmental_differences: list[EnvironmentDiff] = Field(default_factory=list)
    diagnostic_delta: FindingDelta
    security_delta: FindingDelta
    test_delta: TestDelta
    metrics_delta: dict[str, Any] = Field(default_factory=dict)
