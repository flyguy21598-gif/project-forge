"""Unit and integration tests for MODULE A (Repository Intelligence)."""

from __future__ import annotations

from pathlib import Path

import pytest

from forge.analyzers.repository import analyze_repository
from forge.config import AnalysisConfig


def test_inventory_validation_fixture(validation_fixture_path: Path) -> None:
    inv, text_cache = analyze_repository(validation_fixture_path, AnalysisConfig())

    assert inv.repo_name == "validation_fixture"
    assert inv.total_files >= 12
    assert inv.total_source_files >= 7
    assert inv.total_lines > 100
    assert len(inv.project_fingerprint) == 64

    lang_names = {l.language for l in inv.languages}
    assert "Python" in lang_names
    assert "JSON" in lang_names

    dep_names = {d.name.lower() for d in inv.dependencies}
    assert "pyyaml" in dep_names
    assert "requests" in dep_names
    assert "flask" in dep_names

    assert "requirements.txt" in inv.config_files
    assert "config/broken_config.json" in inv.config_files

    missing_names = {m.name for m in inv.missing_documentation}
    assert any("README" in n for n in missing_names)
    assert "LICENSE" in missing_names

    suspicious_paths = {s.path for s in inv.suspicious_or_unused_files}
    assert "scratch.bak" in suspicious_paths

    # Duplicated code block between duplicated_a.py and duplicated_b.py
    assert len(inv.duplicated_blocks) >= 1
    dup_files = {
        occ.file_path for block in inv.duplicated_blocks for occ in block.occurrences
    }
    assert "src/duplicated_a.py" in dup_files
    assert "src/duplicated_b.py" in dup_files
    assert "src/calculator.py" in text_cache


def test_fingerprint_determinism_and_change_sensitivity(mutable_fixture_copy: Path) -> None:
    cfg = AnalysisConfig()
    inv1, _ = analyze_repository(mutable_fixture_copy, cfg)
    inv2, _ = analyze_repository(mutable_fixture_copy, cfg)
    assert inv1.project_fingerprint == inv2.project_fingerprint

    # Modifying a file must change the SHA-256 fingerprint
    calc = mutable_fixture_copy / "src" / "calculator.py"
    calc.write_text(calc.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    inv3, _ = analyze_repository(mutable_fixture_copy, cfg)
    assert inv3.project_fingerprint != inv1.project_fingerprint


def test_invalid_repo_paths_raise_errors(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        analyze_repository(tmp_path / "does_not_exist", AnalysisConfig())

    f = tmp_path / "regular_file.txt"
    f.write_text("hello", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        analyze_repository(f, AnalysisConfig())
