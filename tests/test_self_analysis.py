"""Self-analysis test: run PROJECT FORGE against its own source repository."""

from __future__ import annotations

from pathlib import Path

from forge.config import AnalysisConfig, DEFAULT_IGNORE_DIRS
from forge.engine.orchestrator import ForgeOrchestrator


def test_project_forge_self_analysis(
    orchestrator: ForgeOrchestrator, project_root: Path
) -> None:
    # Exclude validation_fixture (deliberately planted defects) when analyzing Forge's own product code
    cfg = AnalysisConfig(
        ignore_dirs=list(DEFAULT_IGNORE_DIRS) + ["validation_fixture"],
        run_tests=False,
    )
    run = orchestrator.execute_analysis(project_root, config=cfg)

    assert run.inventory.repo_name == "project-forge"
    assert run.inventory.total_files >= 20

    fw_names = {fw.name for fw in run.inventory.frameworks}
    assert "FastAPI" in fw_names
    assert "React" in fw_names
    assert "Vite" in fw_names
    assert "Pytest" in fw_names
    assert "TypeScript" in fw_names

    # PROJECT FORGE's own codebase must have ZERO syntax errors and ZERO broken configs
    syntax_errors = [d for d in run.diagnostics if d.category == "syntax"]
    config_errors = [d for d in run.diagnostics if d.category == "configuration"]
    assert syntax_errors == [], f"Unexpected syntax errors in Forge: {syntax_errors}"
    assert config_errors == [], f"Unexpected config errors in Forge: {config_errors}"

    # PROJECT FORGE's own codebase must have ZERO critical/high security defects
    crit_high_sec = [
        s for s in run.security_findings if s.severity.value in {"critical", "high"}
    ]
    assert crit_high_sec == [], f"Unexpected critical/high security findings in Forge: {crit_high_sec}"

    # Must generate all 7 reports cleanly
    assert len(run.reports) == 7
    assert run.time_savings.estimated_time_saved_minutes > 30.0
