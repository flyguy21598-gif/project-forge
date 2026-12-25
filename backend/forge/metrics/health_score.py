"""Transparent, evidence-based Engineering Health Score & SVG Shield Badge renderer."""

from __future__ import annotations

from html import escape

from forge.models import (
    DiagnosticFinding,
    HealthScoreBreakdown,
    HealthScoreComponent,
    RepositoryInventory,
    SecurityFinding,
    Severity,
    TestLabResult,
)


def _grade_for_score(score: int) -> str:
    if score >= 95:
        return "A+"
    if score >= 90:
        return "A"
    if score >= 85:
        return "A-"
    if score >= 80:
        return "B+"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    if score >= 50:
        return "D"
    return "F"


def compute_health_score(
    inventory: RepositoryInventory,
    diagnostics: list[DiagnosticFinding],
    security_findings: list[SecurityFinding],
    test_result: TestLabResult,
) -> HealthScoreBreakdown:
    """Compute a deterministic 0-100 health score with explicit capped deductions."""
    components: list[HealthScoreComponent] = []
    score = 100.0

    # 1. Confirmed blocking defects (syntax, broken imports, broken configs)
    blocking = [
        d
        for d in diagnostics
        if d.evidence_status == "confirmed"
        and d.category in {"syntax", "broken_import", "configuration"}
    ]
    if blocking:
        ded = min(35.0, len(blocking) * 8.0)
        score -= ded
        components.append(
            HealthScoreComponent(
                category="blocking_defects",
                deduction=ded,
                reason=f"{len(blocking)} confirmed syntax, import, or configuration defect(s).",
            )
        )

    # 2. Security findings by severity
    sec_raw = 0.0
    for s in security_findings:
        if s.severity == Severity.CRITICAL:
            sec_raw += 12.0
        elif s.severity == Severity.HIGH:
            sec_raw += 6.0
        elif s.severity == Severity.MEDIUM:
            sec_raw += 2.0
        else:
            sec_raw += 0.5
    if sec_raw > 0:
        ded = min(35.0, round(sec_raw, 1))
        score -= ded
        components.append(
            HealthScoreComponent(
                category="security_indicators",
                deduction=ded,
                reason=f"{len(security_findings)} static security indicator(s) / advisory match(es).",
            )
        )

    # 3. Executed test failures / errors
    if test_result.executed and (test_result.failed + test_result.errors) > 0:
        fail_total = test_result.failed + test_result.errors
        ded = min(25.0, fail_total * 5.0)
        score -= ded
        components.append(
            HealthScoreComponent(
                category="failing_tests",
                deduction=ded,
                reason=f"{fail_total} failing/errored executed test case(s).",
            )
        )

    # 4. Other non-blocking diagnostics (runtime risks, error handling, maintainability)
    other_diags = [
        d
        for d in diagnostics
        if d not in blocking and d.severity in {Severity.HIGH, Severity.MEDIUM}
    ]
    if other_diags:
        ded = min(15.0, len(other_diags) * 1.5)
        score -= ded
        components.append(
            HealthScoreComponent(
                category="code_quality_diagnostics",
                deduction=round(ded, 1),
                reason=f"{len(other_diags)} medium/high code quality or maintainability finding(s).",
            )
        )

    # 5. Code duplication blocks
    if inventory.duplicated_blocks:
        ded = min(10.0, len(inventory.duplicated_blocks) * 2.0)
        score -= ded
        components.append(
            HealthScoreComponent(
                category="duplication",
                deduction=ded,
                reason=f"{len(inventory.duplicated_blocks)} duplicated code block(s) detected.",
            )
        )

    # 6. Missing high-importance docs
    high_docs = [m for m in inventory.missing_documentation if m.importance == "high"]
    if high_docs:
        ded = 5.0
        score -= ded
        components.append(
            HealthScoreComponent(
                category="missing_documentation",
                deduction=ded,
                reason=f"Missing high-importance documentation ({', '.join(m.name for m in high_docs)}).",
            )
        )

    final_score = max(0, min(100, int(round(score))))
    return HealthScoreBreakdown(
        score=final_score,
        grade=_grade_for_score(final_score),
        components=components,
    )


def render_health_badge_svg(health: HealthScoreBreakdown, label: str = "PROJECT FORGE") -> str:
    """Render a clean, self-contained flat SVG shield badge for READMEs and dashboards."""
    value = f"{health.grade} ({health.score}/100)"
    if health.score >= 85:
        color = "#1f7a4c"
    elif health.score >= 70:
        color = "#2563a6"
    elif health.score >= 50:
        color = "#b4690e"
    else:
        color = "#b91c1c"

    safe_label = escape(label)
    safe_value = escape(value)
    lw = max(84, len(label) * 7 + 16)
    rw = max(78, len(value) * 7 + 18)
    total_w = lw + rw

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="22" role="img" aria-label="{safe_label}: {safe_value}">
  <title>{safe_label}: {safe_value}</title>
  <clipPath id="r"><rect width="{total_w}" height="22" rx="4" fill="#fff"/></clipPath>
  <g clip-path="url(#r)">
    <rect width="{lw}" height="22" fill="#1b2432"/>
    <rect x="{lw}" width="{rw}" height="22" fill="{color}"/>
  </g>
  <g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11" font-weight="600">
    <text x="{lw / 2:.1f}" y="15">{safe_label}</text>
    <text x="{lw + rw / 2:.1f}" y="15">{safe_value}</text>
  </g>
</svg>
"""
