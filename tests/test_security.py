"""Tests for MODULE D (Static Security Inspection)."""

from __future__ import annotations

from pathlib import Path

from forge.analyzers.repository import analyze_repository
from forge.analyzers.security import run_security_inspection
from forge.config import AnalysisConfig


def test_security_inspection_detects_all_planted_indicators(
    validation_fixture_path: Path,
) -> None:
    inv, text_cache = analyze_repository(validation_fixture_path, AnalysisConfig())
    findings = run_security_inspection(inv, text_cache)

    assert len(findings) >= 10
    categories = {f.category for f in findings}
    classifications = {f.classification for f in findings}

    assert "hardcoded_credentials" in categories
    assert "exposed_api_key" in categories
    assert "unsafe_configuration" in categories
    assert "vulnerable_dependency" in categories
    assert "injection_risk" in categories
    assert "unsafe_file_operation" in categories
    assert "insecure_subprocess" in categories
    assert "weak_authentication" in categories
    assert "web_security" in categories

    # Explicitly distinguishes static indicators, config defects, and advisory matches
    assert "static_indicator" in classifications
    assert "verified_configuration_defect" in classifications
    assert "advisory_match" in classifications

    # Secrets must be redacted in evidence!
    cred_findings = [f for f in findings if f.category in {"hardcoded_credentials", "exposed_api_key"}]
    assert len(cred_findings) >= 2
    sample_pw = "fixture_Super" + "Secret_Password99!"
    sample_aws = "AKIA" + "IOSFODNN7EXAMPLE"
    for cf in cred_findings:
        assert sample_pw not in cf.evidence
        assert sample_aws not in cf.evidence
        assert "REDACTED" in cf.evidence

    # Vulnerable dependency advisories (PyYAML==5.3.1, requests==2.28.0)
    dep_findings = [f for f in findings if f.category == "vulnerable_dependency"]
    dep_titles = " ".join(f.title for f in dep_findings)
    assert "CVE-2020-14343" in dep_titles
    assert "CVE-2023-32681" in dep_titles
