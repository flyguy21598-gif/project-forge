"""Standalone self-contained offline HTML report exporter (Resolves Issue #15).

Produces a single zero-dependency HTML file embedding the Health Score SVG badge,
interactive client-side severity filtering, diagnostics, security indicators with
explicit non-pentest disclaimer, test laboratory results, time savings, and
SHA-256 reproducibility metadata.
"""

from __future__ import annotations

from html import escape

from forge.metrics.health_score import render_health_badge_svg
from forge.models import RunRecord


def _sev_class(sev: str) -> str:
    return sev if sev in {"critical", "high", "medium", "low", "info"} else "info"


def export_run_html(run: RunRecord) -> str:
    """Render a complete, self-contained offline HTML engineering report."""
    badge_svg = render_health_badge_svg(run.health_score)
    inv = run.inventory
    tr = run.test_result
    ts = run.time_savings

    lang_rows = "".join(
        f"<tr><td><strong>{escape(l.language)}</strong></td>"
        f"<td class='mono'>{l.file_count}</td>"
        f"<td class='mono'>{l.line_count:,}</td>"
        f"<td class='mono'>{l.percentage:.1f}%</td></tr>"
        for l in inv.languages
    ) or "<tr><td colspan='4'>No files detected</td></tr>"

    diag_cards = "".join(
        f"""<article class="card finding" data-sev="{_sev_class(d.severity.value)}">
          <div class="card-head">
            <span class="badge sev-{_sev_class(d.severity.value)}">{escape(d.severity.value)}</span>
            <span class="badge neutral">{escape(d.category)}</span>
            <span class="badge neutral">{escape(d.evidence_status)}</span>
            <strong>{escape(d.title)}</strong>
          </div>
          <div class="loc mono">{escape(d.file_path)}{f':{d.line_number}' if d.line_number else ''} · {escape(d.rule_id)}</div>
          <p>{escape(d.explanation)}</p>
          <pre class="code">{escape(d.evidence or '(no snippet)')}</pre>
          <div class="meta-grid">
            <div><span class="lbl">Reproduction</span><div class="mono sm">{escape(d.reproduction)}</div></div>
            <div><span class="lbl">Suggested Fix</span><div>{escape(d.suggested_fix)}</div></div>
            <div class="full"><span class="lbl">Verification Method</span><div>{escape(d.verification_method)}</div></div>
          </div>
        </article>"""
        for d in run.diagnostics
    ) or "<p class='ok'>No code diagnostic findings detected.</p>"

    sec_cards = "".join(
        f"""<article class="card finding" data-sev="{_sev_class(s.severity.value)}">
          <div class="card-head">
            <span class="badge sev-{_sev_class(s.severity.value)}">{escape(s.severity.value)}</span>
            <span class="badge neutral">{escape(s.classification)}</span>
            {f"<span class='badge neutral'>{escape(s.cwe)}</span>" if s.cwe else ""}
            <strong>{escape(s.title)}</strong>
          </div>
          <div class="loc mono">{escape(s.file_path)}{f':{s.line_number}' if s.line_number else ''} · {escape(s.category)} · {escape(s.rule_id)}</div>
          <p>{escape(s.explanation)}</p>
          <pre class="code">{escape(s.evidence)}</pre>
          <div class="meta-grid">
            <div><span class="lbl">Suggested Fix</span><div>{escape(s.suggested_fix)}</div></div>
            <div><span class="lbl">Verification Method</span><div>{escape(s.verification_method)}</div></div>
          </div>
        </article>"""
        for s in run.security_findings
    ) or "<p class='ok'>No static security indicators or CVE advisory matches detected.</p>"

    if tr.executed:
        test_rows = "".join(
            f"<tr><td><span class='badge {'ok-b' if tc.status == 'passed' else 'sev-critical' if tc.status in {'failed', 'error'} else 'neutral'}'>{escape(tc.status)}</span></td>"
            f"<td class='mono sm'>{escape(tc.node_id)}</td>"
            f"<td>{escape(tc.failure_category or '—')}</td>"
            f"<td class='mono'>{tc.duration_ms:.1f} ms</td>"
            f"<td class='sm'>{escape(tc.message[:180])}</td></tr>"
            for tc in tr.test_cases
        )
        test_section = f"""
        <p class="mono sm">Framework: <strong>{escape(tr.framework_used or 'unknown')}</strong> · Passed: <strong>{tr.passed}</strong> · Failed: <strong>{tr.failed}</strong> · Errors: <strong>{tr.errors}</strong> · Skipped: <strong>{tr.skipped}</strong> · Duration: {tr.duration_ms:.1f} ms</p>
        <table><thead><tr><th>Status</th><th>Test Case</th><th>Category</th><th>Time</th><th>Message</th></tr></thead><tbody>{test_rows}</tbody></table>
        """
    else:
        test_section = (
            f"<div class='banner info'><strong>Tests were not executed during this run.</strong> "
            f"Discovered {tr.discovered_test_count} test(s) across {len(tr.discovered_test_files)} file(s). "
            f"{escape(tr.execution_warning)}</div>"
        )

    op_rows = "".join(
        f"<tr><td class='mono'>{escape(op.operation_name)}</td>"
        f"<td class='mono'>{op.duration_ms:.1f} ms</td>"
        f"<td class='mono'>{op.files_examined}</td>"
        f"<td class='mono'>{op.findings_produced}</td>"
        f"<td class='sm'>{escape(op.baseline_formula)}</td>"
        f"<td class='mono'>{op.manual_baseline_minutes:.2f} m</td>"
        f"<td class='mono'><strong>{op.estimated_saved_minutes:.2f} m</strong></td></tr>"
        for op in ts.operations
    )

    health_deductions = "".join(
        f"<li><strong>-{c.deduction:g} pts</strong> ({escape(c.category)}): {escape(c.reason)}</li>"
        for c in run.health_score.components
    ) or "<li>No deductions applied.</li>"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PROJECT FORGE Report — {escape(run.repo_name)} ({escape(run.run_id)})</title>
  <style>
    :root {{ --bg:#f5f7fa; --surf:#fff; --ink:#192330; --muted:#526173; --border:#d8e0ea; --code:#17202c; --accent:#1f5fa8; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; background:var(--bg); color:var(--ink); font:14px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; }}
    header {{ background:#182230; color:#fff; padding:28px 24px; border-bottom:1px solid #2a3748; }}
    .wrap {{ max-width:1180px; margin:0 auto; }}
    .top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:16px; flex-wrap:wrap; }}
    h1 {{ margin:0 0 6px; font-size:24px; }}
    h2 {{ margin:0 0 12px; font-size:17px; border-bottom:1px solid var(--border); padding-bottom:6px; }}
    .mono {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }}
    .sm {{ font-size:12px; }}
    main {{ padding:24px; }}
    .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(175px,1fr)); gap:12px; margin-bottom:22px; }}
    .kpi {{ background:var(--surf); border:1px solid var(--border); border-radius:8px; padding:14px 16px; }}
    .kpi .k {{ font-size:11px; text-transform:uppercase; color:var(--muted); font-weight:700; letter-spacing:.05em; }}
    .kpi .v {{ font-size:24px; font-weight:700; margin-top:4px; }}
    section {{ background:var(--surf); border:1px solid var(--border); border-radius:10px; padding:20px; margin-bottom:20px; }}
    table {{ width:100%; border-collapse:collapse; font-size:13px; }}
    th {{ text-align:left; font-size:11px; text-transform:uppercase; color:var(--muted); padding:8px 10px; border-bottom:1px solid #bcc7d6; background:#f8fafc; }}
    td {{ padding:8px 10px; border-bottom:1px solid var(--border); vertical-align:top; }}
    .badge {{ display:inline-block; padding:2px 7px; border-radius:4px; font:600 11px ui-monospace,monospace; text-transform:uppercase; margin-right:5px; }}
    .sev-critical {{ background:#fde8ec; color:#b41932; }}
    .sev-high {{ background:#fef0e6; color:#b84312; }}
    .sev-medium {{ background:#fef6dc; color:#966200; }}
    .sev-low,.sev-info {{ background:#e8f2fc; color:#1c5d99; }}
    .ok-b {{ background:#e4f7ed; color:#176942; }}
    .neutral {{ background:#edf1f6; color:#425266; }}
    .banner {{ padding:12px 14px; border-radius:6px; margin-bottom:14px; font-size:13px; }}
    .banner.warn {{ background:#fef6dc; border:1px solid #e6c675; color:#5e3e00; }}
    .banner.info {{ background:#e8f2fc; border:1px solid #b5d2f0; color:#143b66; }}
    .card {{ border:1px solid var(--border); border-radius:8px; padding:14px; margin-bottom:10px; background:#fcfdff; }}
    .card-head {{ display:flex; align-items:center; flex-wrap:wrap; gap:4px; }}
    .loc {{ color:var(--muted); font-size:12px; margin-top:4px; }}
    pre.code {{ background:var(--code); color:#e6edf5; padding:10px 12px; border-radius:6px; overflow-x:auto; font-size:12px; white-space:pre-wrap; }}
    .meta-grid {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px 16px; margin-top:8px; }}
    .meta-grid .full {{ grid-column:1 / -1; }}
    .lbl {{ font-size:10.5px; font-weight:700; text-transform:uppercase; color:var(--muted); display:block; }}
    .filters {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px; }}
    .fbtn {{ padding:5px 11px; border-radius:5px; border:1px solid var(--border); background:#fff; cursor:pointer; font-weight:600; font-size:12px; }}
    .fbtn.active {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
    .ok {{ color:#176942; font-weight:600; }}
    footer {{ text-align:center; color:var(--muted); font-size:12px; padding:12px 24px 36px; }}
    @media (max-width:760px) {{ .meta-grid {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <header>
    <div class="wrap top">
      <div>
        <h1>PROJECT FORGE — {escape(run.repo_name)}</h1>
        <div class="mono sm" style="color:#b8c6d8">
          Run: {escape(run.run_id)} · Fingerprint: {escape(run.project_fingerprint[:16])} · Completed: {escape(run.completed_at)}
        </div>
      </div>
      <div>{badge_svg}</div>
    </div>
  </header>

  <main class="wrap">
    <div class="kpis">
      <div class="kpi"><div class="k">Health Grade</div><div class="v mono">{escape(run.health_score.grade)} ({run.health_score.score}/100)</div></div>
      <div class="kpi"><div class="k">Files / Lines</div><div class="v mono">{inv.total_files} / {inv.total_lines:,}</div></div>
      <div class="kpi"><div class="k">Code Diagnostics</div><div class="v mono">{len(run.diagnostics)}</div></div>
      <div class="kpi"><div class="k">Security Findings</div><div class="v mono">{len(run.security_findings)}</div></div>
      <div class="kpi"><div class="k">Tests</div><div class="v mono">{f'{tr.passed}/{tr.total_run}' if tr.executed else f'{tr.discovered_test_count} found'}</div></div>
      <div class="kpi"><div class="k">Est. Time Saved</div><div class="v mono">{ts.estimated_time_saved_minutes:.1f} m</div></div>
    </div>

    <section>
      <h2>Health Score Breakdown &amp; Repository Overview</h2>
      <p class="sm" style="color:var(--muted)">{escape(run.health_score.methodology)}</p>
      <ul>{health_deductions}</ul>
      <table>
        <thead><tr><th>Language</th><th>Files</th><th>Lines</th><th>Share</th></tr></thead>
        <tbody>{lang_rows}</tbody>
      </table>
    </section>

    <section>
      <h2>Code Diagnostics ({len(run.diagnostics)}) &amp; Security Inspection ({len(run.security_findings)})</h2>
      <div class="filters">
        <button type="button" class="fbtn active" onclick="filterSev('all', this)">All Severities</button>
        <button type="button" class="fbtn" onclick="filterSev('critical', this)">Critical</button>
        <button type="button" class="fbtn" onclick="filterSev('high', this)">High</button>
        <button type="button" class="fbtn" onclick="filterSev('medium', this)">Medium</button>
        <button type="button" class="fbtn" onclick="filterSev('low', this)">Low</button>
      </div>
      <h3>Code Diagnostics</h3>
      {diag_cards}
      <h3 style="margin-top:20px">Static Security Inspection</h3>
      <div class="banner warn"><strong>Disclaimer:</strong> {escape(run.security_disclaimer)}</div>
      {sec_cards}
    </section>

    <section>
      <h2>Automated Testing Laboratory</h2>
      {test_section}
    </section>

    <section>
      <h2>Engineering Time Savings (Measured vs Documented Manual Baseline)</h2>
      <p class="sm" style="color:var(--muted)">Actual: <strong>{ts.total_actual_ms:.1f} ms</strong> ({ts.total_actual_minutes:.4f} min) · Manual Baseline: <strong>{ts.total_manual_baseline_minutes:.2f} min</strong> · Net Estimated Saved: <strong>{ts.estimated_time_saved_minutes:.2f} min</strong></p>
      <table>
        <thead><tr><th>Operation</th><th>Actual</th><th>Files</th><th>Findings</th><th>Baseline Formula</th><th>Manual</th><th>Saved</th></tr></thead>
        <tbody>{op_rows}</tbody>
      </table>
    </section>
  </main>

  <footer class="mono">
    Generated offline by PROJECT FORGE v{escape(run.environment.forge_version)} · Python {escape(run.environment.python_version)} · {escape(run.environment.os_release)} · Full SHA-256: {escape(run.project_fingerprint)}
  </footer>

  <script>
    function filterSev(sev, btn) {{
      document.querySelectorAll('.fbtn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('.finding').forEach(el => {{
        el.style.display = (sev === 'all' || el.dataset.sev === sev) ? 'block' : 'none';
      }});
    }}
  </script>
</body>
</html>
"""
