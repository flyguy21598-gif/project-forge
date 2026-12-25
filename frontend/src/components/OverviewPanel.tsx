import React from 'react';
import { api } from '../api';
import type { RunRecord } from '../types';

const LANG_COLORS = [
  'hsl(212, 68%, 42%)',
  'hsl(192, 65%, 38%)',
  'hsl(152, 54%, 38%)',
  'hsl(36, 78%, 46%)',
  'hsl(18, 72%, 48%)',
  'hsl(225, 22%, 52%)',
];

interface OverviewPanelProps {
  run: RunRecord;
  onNavigateTab: (tab: string) => void;
}

export const OverviewPanel: React.FC<OverviewPanelProps> = ({ run, onNavigateTab }) => {
  const { inventory, diagnostics, security_findings, test_result, time_savings, health_score } = run;
  const criticalHighDiag = diagnostics.filter(
    (d) => d.severity === 'critical' || d.severity === 'high'
  ).length;
  const criticalHighSec = security_findings.filter(
    (s) => s.severity === 'critical' || s.severity === 'high'
  ).length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* KPI Strip */}
      <div className="kpi-grid">
        {health_score && (
          <div className="kpi-card">
            <div className="kpi-label">Engineering Health</div>
            <div className="kpi-value">
              {health_score.grade} · {health_score.score}
            </div>
            <div className="kpi-sub" style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '8px' }}>
              <img
                src={api.badgeSvgUrl(run.run_id)}
                alt={`Health ${health_score.grade}`}
                style={{ height: '20px' }}
              />
            </div>
          </div>
        )}

        <div className="kpi-card">
          <div className="kpi-label">Repository Scope</div>
          <div className="kpi-value">{inventory.total_files}</div>
          <div className="kpi-sub">
            {inventory.total_source_files} source files · {inventory.total_lines.toLocaleString()} lines
          </div>
        </div>

        <div className="kpi-card" style={{ cursor: 'pointer' }} onClick={() => onNavigateTab('diagnostics')}>
          <div className="kpi-label">Code Diagnostics</div>
          <div className="kpi-value">{diagnostics.length}</div>
          <div className="kpi-sub">{criticalHighDiag} critical / high severity</div>
        </div>

        <div className="kpi-card" style={{ cursor: 'pointer' }} onClick={() => onNavigateTab('security')}>
          <div className="kpi-label">Security Inspection</div>
          <div className="kpi-value">{security_findings.length}</div>
          <div className="kpi-sub">{criticalHighSec} critical / high indicators</div>
        </div>

        <div className="kpi-card" style={{ cursor: 'pointer' }} onClick={() => onNavigateTab('tests')}>
          <div className="kpi-label">Test Laboratory</div>
          <div className="kpi-value">
            {test_result.executed
              ? `${test_result.passed}/${test_result.total_run}`
              : `${test_result.discovered_test_count}`}
          </div>
          <div className="kpi-sub">
            {test_result.executed
              ? `${test_result.failed} failed · ${test_result.errors} errors`
              : 'Discovered (awaiting user confirmation)'}
          </div>
        </div>

        <div className="kpi-card" style={{ cursor: 'pointer' }} onClick={() => onNavigateTab('time')}>
          <div className="kpi-label">Est. Time Saved</div>
          <div className="kpi-value">{time_savings.estimated_time_saved_minutes.toFixed(1)}m</div>
          <div className="kpi-sub">
            Actual {(time_savings.total_actual_ms / 1000).toFixed(2)}s vs{' '}
            {time_savings.total_manual_baseline_minutes.toFixed(1)}m baseline
          </div>
        </div>
      </div>

      {/* Languages + Frameworks */}
      <div className="two-col">
        <section className="surface">
          <div className="surface-header">
            <h2>Language Distribution</h2>
            <span className="muted mono" style={{ fontSize: '12px' }}>
              {inventory.languages.length} detected
            </span>
          </div>
          {inventory.languages.length > 0 && (
            <div className="lang-bar">
              {inventory.languages.slice(0, 6).map((lang, i) => (
                <div
                  key={lang.language}
                  title={`${lang.language}: ${lang.percentage}%`}
                  style={{
                    width: `${Math.max(lang.percentage, 1)}%`,
                    background: LANG_COLORS[i % LANG_COLORS.length],
                  }}
                />
              ))}
            </div>
          )}
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Language</th>
                  <th>Files</th>
                  <th>Lines</th>
                  <th>Share</th>
                </tr>
              </thead>
              <tbody>
                {inventory.languages.map((lang) => (
                  <tr key={lang.language}>
                    <td>
                      <strong>{lang.language}</strong>
                    </td>
                    <td className="mono">{lang.file_count}</td>
                    <td className="mono">{lang.line_count.toLocaleString()}</td>
                    <td className="mono">{lang.percentage.toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="surface">
          <div className="surface-header">
            <h2>Frameworks &amp; Entry Points</h2>
            <span className="muted mono" style={{ fontSize: '12px' }}>
              {inventory.dependencies.length} deps declared
            </span>
          </div>

          <h3 style={{ fontSize: '12.5px', textTransform: 'uppercase', color: 'var(--text-muted)', margin: '0 0 8px' }}>
            Detected Frameworks
          </h3>
          {inventory.frameworks.length === 0 ? (
            <p className="muted">No specific frameworks detected.</p>
          ) : (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', marginBottom: '16px' }}>
              {inventory.frameworks.map((fw) => (
                <span key={fw.name} className="badge badge-neutral" title={fw.evidence_files.join(', ')}>
                  {fw.name} · {fw.category}
                </span>
              ))}
            </div>
          )}

          <h3 style={{ fontSize: '12.5px', textTransform: 'uppercase', color: 'var(--text-muted)', margin: '12px 0 8px' }}>
            Build &amp; Execution Entry Points ({inventory.entry_points.length})
          </h3>
          {inventory.entry_points.length === 0 ? (
            <p className="muted">No entry points detected.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Path</th>
                    <th>Kind</th>
                    <th>Description</th>
                  </tr>
                </thead>
                <tbody>
                  {inventory.entry_points.slice(0, 12).map((ep, idx) => (
                    <tr key={`${ep.path}-${ep.kind}-${idx}`}>
                      <td className="mono" style={{ fontSize: '12px' }}>{ep.path}</td>
                      <td><span className="badge badge-neutral">{ep.kind}</span></td>
                      <td>{ep.description}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Missing Docs + Suspicious/Unused + Duplication */}
      <div className="two-col">
        <section className="surface">
          <div className="surface-header">
            <h2>Missing Documentation ({inventory.missing_documentation.length})</h2>
          </div>
          {inventory.missing_documentation.length === 0 ? (
            <div className="banner banner-pass">All baseline repository documentation files are present.</div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>Importance</th>
                    <th>Rationale</th>
                  </tr>
                </thead>
                <tbody>
                  {inventory.missing_documentation.map((m) => (
                    <tr key={m.name}>
                      <td className="mono">{m.expected_path}</td>
                      <td>
                        <span className={`badge badge-${m.importance === 'high' ? 'high' : m.importance === 'medium' ? 'medium' : 'low'}`}>
                          {m.importance}
                        </span>
                      </td>
                      <td>{m.rationale}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="surface">
          <div className="surface-header">
            <h2>Suspicious or Potentially Unused Files ({inventory.suspicious_or_unused_files.length})</h2>
          </div>
          {inventory.suspicious_or_unused_files.length === 0 ? (
            <div className="banner banner-pass">No suspicious, temporary, or unreferenced files flagged.</div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>File</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {inventory.suspicious_or_unused_files.slice(0, 20).map((s) => (
                    <tr key={s.path}>
                      <td className="mono" style={{ fontSize: '12px' }}>{s.path}</td>
                      <td>{s.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Reproducibility metadata & Environment */}
      <section className="surface">
        <div className="surface-header">
          <h2>Reproducibility Metadata</h2>
          <span className="badge badge-neutral">FORGE v{run.environment.forge_version}</span>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <tbody>
              <tr>
                <th style={{ width: '220px' }}>Run ID</th>
                <td className="mono">{run.run_id}</td>
                <th style={{ width: '220px' }}>Project Fingerprint (SHA-256)</th>
                <td className="mono" style={{ wordBreak: 'break-all' }}>{run.project_fingerprint}</td>
              </tr>
              <tr>
                <th>Platform / Python</th>
                <td className="mono">{run.environment.os_release} · Python {run.environment.python_version}</td>
                <th>Tool Versions</th>
                <td className="mono" style={{ fontSize: '12px' }}>
                  {Object.entries(run.environment.tool_versions)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(' | ')}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
