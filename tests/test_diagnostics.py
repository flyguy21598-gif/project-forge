"""Tests for MODULE B (Automated Code Diagnostics)."""

from __future__ import annotations

from pathlib import Path

from forge.analyzers.diagnostics import run_code_diagnostics
from forge.analyzers.repository import analyze_repository
from forge.config import AnalysisConfig


def test_diagnostics_detects_all_planted_fixture_defects(validation_fixture_path: Path) -> None:
    cfg = AnalysisConfig()
    inv, text_cache = analyze_repository(validation_fixture_path, cfg)
    findings = run_code_diagnostics(inv, text_cache, cfg)

    assert len(findings) >= 10
    categories = {f.category for f in findings}
    rules = {f.rule_id for f in findings}

    # 1. Syntax error in src/broken_syntax.py
    assert "syntax" in categories
    syntax_hits = [f for f in findings if f.rule_id == "DIAG-SYNTAX-001"]
    assert any(f.file_path == "src/broken_syntax.py" and f.evidence_status == "confirmed" for f in syntax_hits)

    # 2. Broken imports (both unresolved third-party and broken relative)
    assert "broken_import" in categories
    import_hits = [f for f in findings if f.category == "broken_import"]
    assert any("nonexistent_phantom_library_xyz" in f.title for f in import_hits)
    assert any("does_not_exist_local" in f.title for f in import_hits)

    # 3. Dependency inconsistencies (undeclared pydantic + unpinned flask)
    assert "dependency" in categories
    assert any(f.rule_id == "DIAG-DEP-001" and "pydantic" in f.title for f in findings)
    assert any(f.rule_id == "DIAG-DEP-003" and "flask" in f.title for f in findings)

    # 4. Configuration error (broken JSON)
    assert "configuration" in categories
    assert any(
        f.rule_id == "DIAG-CONFIG-001" and f.file_path == "config/broken_config.json"
        for f in findings
    )

    # 5. Runtime failures (mutable default, div-by-zero, unclosed open)
    assert "runtime_risk" in categories
    assert "DIAG-RUNTIME-001" in rules  # mutable default
    assert "DIAG-RUNTIME-002" in rules  # div by zero
    assert "DIAG-RUNTIME-003" in rules  # unclosed open

    # 6. Code duplication
    assert "duplication" in categories
    assert "DIAG-DUP-001" in rules

    # 7. Dead code indicators (unreachable + unused import + unused function)
    assert "dead_code" in categories
    assert "DIAG-DEAD-001" in rules
    assert "DIAG-DEAD-002" in rules

    # 8. Missing error handling (bare except)
    assert "error_handling" in categories
    assert "DIAG-ERR-001" in rules

    # 9. Performance bottlenecks (triple nested loop, re.compile in loop, += string in loop)
    assert "performance" in categories
    assert "DIAG-PERF-001" in rules
    assert "DIAG-PERF-002" in rules
    assert "DIAG-PERF-003" in rules

    # 10. Inadequate test coverage
    assert "test_coverage" in categories

    # Verify every finding provides all 6 mandatory attributes
    for f in findings:
        assert f.file_path
        assert f.severity is not None
        assert len(f.explanation) > 10
        assert len(f.reproduction) > 5
        assert len(f.suggested_fix) > 10
        assert len(f.verification_method) > 10
        assert f.evidence_status in {"confirmed", "static_indicator"}
