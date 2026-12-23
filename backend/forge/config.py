"""Configuration models and defaults for PROJECT FORGE."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


DEFAULT_IGNORE_DIRS: list[str] = [
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "coverage",
    ".tox",
    ".eggs",
    "*.egg-info",
    ".forge_data",
    "target",
]


class ManualBaselineConfig(BaseModel):
    """Explicitly documented manual engineering time baselines (in minutes).

    Users can adjust every baseline value to match their team's actual workflow.
    Base minutes represent fixed setup/review overhead for a repository, and
    per-10-files scaling accounts for repository size.
    """

    repository_inventory_base_min: float = Field(
        default=10.0,
        ge=0.0,
        le=480.0,
        description="Manual baseline minutes to map structure, languages, deps, entry points, and missing docs.",
    )
    repository_inventory_per_10_files_min: float = Field(
        default=1.0,
        ge=0.0,
        le=60.0,
        description="Additional manual minutes per 10 source files inspected during inventory.",
    )
    code_diagnostics_base_min: float = Field(
        default=12.0,
        ge=0.0,
        le=480.0,
        description="Manual baseline minutes to inspect syntax, imports, configs, duplication, and maintainability.",
    )
    code_diagnostics_per_10_files_min: float = Field(
        default=2.0,
        ge=0.0,
        le=60.0,
        description="Additional manual minutes per 10 source files reviewed for code diagnostics.",
    )
    security_inspection_base_min: float = Field(
        default=10.0,
        ge=0.0,
        le=480.0,
        description="Manual baseline minutes to audit secrets, injection patterns, unsafe configs, and dependencies.",
    )
    security_inspection_per_10_files_min: float = Field(
        default=1.5,
        ge=0.0,
        le=60.0,
        description="Additional manual minutes per 10 source files audited for security indicators.",
    )
    test_lab_base_min: float = Field(
        default=8.0,
        ge=0.0,
        le=480.0,
        description="Manual baseline minutes to discover, configure, run, categorize, and summarize test suites.",
    )
    documentation_generation_base_min: float = Field(
        default=15.0,
        ge=0.0,
        le=480.0,
        description="Manual baseline minutes to author inventory, architecture, security, dependency, and test reports.",
    )
    reproducibility_export_base_min: float = Field(
        default=5.0,
        ge=0.0,
        le=240.0,
        description="Manual baseline minutes to capture environment versions, checksums, and structured exports.",
    )


class AnalysisConfig(BaseModel):
    """Configuration snapshot for a single PROJECT FORGE execution."""

    ignore_dirs: list[str] = Field(default_factory=lambda: list(DEFAULT_IGNORE_DIRS))
    max_file_size_bytes: int = Field(default=2 * 1024 * 1024, ge=1024)
    min_duplicate_lines: int = Field(default=6, ge=3, le=50)
    max_function_lines: int = Field(default=60, ge=10, le=500)
    max_cyclomatic_complexity: int = Field(default=10, ge=3, le=100)
    test_timeout_seconds: int = Field(default=120, ge=5, le=900)
    run_tests: bool = Field(
        default=False,
        description="Whether to execute discovered tests. Must be paired with explicit user confirmation.",
    )
    user_confirmed_test_execution: bool = Field(
        default=False,
        description="Explicit user confirmation acknowledging execution of local repository test code.",
    )
    selected_test_node_ids: list[str] = Field(
        default_factory=list,
        description="Optional list of specific test node IDs to re-run.",
    )
    generate_reports: bool = Field(default=True)
    manual_baseline: ManualBaselineConfig = Field(default_factory=ManualBaselineConfig)


class AppSettings(BaseModel):
    """Runtime settings for the PROJECT FORGE server and storage."""

    data_dir: Path = Field(
        default_factory=lambda: Path(
            os.environ.get("FORGE_DATA_DIR", str(Path.cwd() / ".forge_data"))
        )
    )
    db_path: Path | None = None
    host: str = Field(default_factory=lambda: os.environ.get("FORGE_HOST", "127.0.0.1"))
    port: int = Field(default_factory=lambda: int(os.environ.get("FORGE_PORT", "8765")))
    log_level: str = Field(default_factory=lambda: os.environ.get("FORGE_LOG_LEVEL", "INFO"))

    def resolved_db_path(self) -> Path:
        if self.db_path is not None:
            return self.db_path
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir / "forge.db"


def load_analysis_config(config_path: str | Path | None = None) -> AnalysisConfig:
    """Load an AnalysisConfig from a JSON file if provided, else return defaults."""
    if config_path is None:
        return AnalysisConfig()
    path = Path(config_path)
    raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return AnalysisConfig.model_validate(raw)
