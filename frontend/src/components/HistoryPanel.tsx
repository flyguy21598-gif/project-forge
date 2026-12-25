import React, { useState } from 'react';
import { api } from '../api';
import type { RunComparison, RunSummary } from '../types';

interface HistoryPanelProps {
  runs: RunSummary[];
  activeRunId: string | null;
  isBusy: boolean;
  onSelectRun: (runId: string) => void;
  onReproduceRun: (runId: string) => void;
  onDeleteRun: (runId: string) => void;
}

export const HistoryPanel: React.FC<HistoryPanelProps> = ({
  runs,
  activeRunId,
  isBusy,
  onSelectRun,
  onReproduceRun,
  onDeleteRun,
}) => {
  const [baseId, setBaseId] = useState<string>(runs[1]?.run_id || runs[0]?.run_id || '');
  const [targetId, setTargetId] = useState<string>(runs[0]?.run_id || '');
  const [comparison, setComparison] = useState<RunComparison | null>(null);
  const [markdownSummary, setMarkdownSummary] = useState<string>('');
  const [showMarkdown, setShowMarkdown] = useState<boolean>(false);
  const [cmpError, setCmpError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);

  const handleCompare = async () => {
    if (!baseId || !targetId) return;
    setComparing(true);
    setCmpError(null);
    setShowMarkdown(false);
    try {
      const [res, md] = await Promise.all([
        api.compareRuns(baseId, targetId),
        api.compareRunsMarkdown(baseId, targetId),
      ]);
      setComparison(res);
      setMarkdownSummary(md);
    } catch (err) {
      setCmpError(err instanceof Error ? err.message : 'Comparison failed');
    } finally {
      setComparing(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
      {/* Run Comparison & Verification Tool */}
      <section className="surface">
        <div className="surface-header">
          <div>
            <h2>Compare &amp; Verify Runs</h2>
            <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
              Compare any two persisted runs to verify whether identified problems were actually
              resolved and inspect environmental differences affecting reproducibility.
            </p>
          </div>
        </div>

        <div className="filter-bar">
          <select
            id="compare-base-select"
            className="select mono"
            style={{ flex: '1 1 240px', fontSize: '12px' }}
            value={baseId}
            onChange={(e) => setBaseId(e.target.value)}
          >
            <option value="">Select Base Run…</option>
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {r.run_id} ({r.repo_name} · {r.diagnostic_count}D/{r.security_count}S)
              </option>
            ))}
          </select>
          <span className="muted">→</span>
          <select
            id="compare-target-select"
            className="select mono"
            style={{ flex: '1 1 240px', fontSize: '12px' }}
            value={targetId}
            onChange={(e) => setTargetId(e.target.value)}
          >
            <option value="">Select Target Run…</option>
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {r.run_id} ({r.repo_name} · {r.diagnostic_count}D/{r.security_count}S)
              </option>
            ))}
          </select>
          <button
            id="compare-runs-btn"
            type="button"
            className="btn btn-primary"
            disabled={!baseId || !targetId || comparing}
            onClick={handleCompare}
          >
            {comparing ? 'Comparing…' : 'Compare Runs'}
          </button>
        </div>

        {cmpError && <div className="banner banner-error">{cmpError}</div>}

        {comparison && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px', marginTop: '12px' }}>
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-label">Fingerprint Match</div>
                <div className="kpi-value">
                  {comparison.same_fingerprint ? 'IDENTICAL' : 'CHANGED'}
                </div>
                <div className="kpi-sub">
                  Exact reproduction: {comparison.exact_reproduction_possible ? 'Yes' : 'No'}
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Diagnostics Resolved</div>
                <div className="kpi-value" style={{ color: 'var(--sev-pass)' }}>
                  {comparison.diagnostic_delta.resolved.length}
                </div>
                <div className="kpi-sub">
                  {comparison.diagnostic_delta.persisting.length} persisting ·{' '}
                  {comparison.diagnostic_delta.newly_introduced.length} new
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Security Resolved</div>
                <div className="kpi-value" style={{ color: 'var(--sev-pass)' }}>
                  {comparison.security_delta.resolved.length}
                </div>
                <div className="kpi-sub">
                  {comparison.security_delta.persisting.length} persisting ·{' '}
                  {comparison.security_delta.newly_introduced.length} new
                </div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Tests Newly Passing</div>
                <div className="kpi-value" style={{ color: 'var(--sev-pass)' }}>
                  {comparison.test_delta.newly_passing.length}
                </div>
                <div className="kpi-sub">
                  {comparison.test_delta.newly_failing.length} newly failing ·{' '}
                  {comparison.test_delta.still_failing.length} still failing
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <button
                id="toggle-pr-markdown-btn"
                type="button"
                className="btn btn-sm"
                onClick={() => setShowMarkdown((s) => !s)}
              >
                {showMarkdown ? 'Hide GitHub PR Markdown Summary' : 'Show GitHub PR Markdown Summary'}
              </button>
              {markdownSummary && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => navigator.clipboard?.writeText(markdownSummary)}
                >
                  Copy PR Markdown
                </button>
              )}
            </div>

            {showMarkdown && markdownSummary && (
              <pre className="code-block">{markdownSummary}</pre>
            )}

            {comparison.environmental_differences.length > 0 && (
              <div className="banner banner-warn">
                <strong>
                  Environmental / Configuration Differences ({comparison.environmental_differences.length})
                </strong>
                {comparison.environmental_differences.map((d) => (
                  <div key={d.field} style={{ fontSize: '12.5px' }}>
                    <span className="mono">{d.field}</span>: <span className="mono">{d.base_value}</span> →{' '}
                    <span className="mono">{d.target_value}</span> — {d.impact}
                  </div>
                ))}
              </div>
            )}

            {(comparison.diagnostic_delta.resolved.length > 0 ||
              comparison.diagnostic_delta.newly_introduced.length > 0) && (
              <div className="two-col">
                <div>
                  <h3 style={{ fontSize: '13px', margin: '0 0 8px' }}>
                    Resolved Diagnostics ({comparison.diagnostic_delta.resolved.length})
                  </h3>
                  <ul className="mono" style={{ margin: 0, paddingLeft: '18px', fontSize: '12px' }}>
                    {comparison.diagnostic_delta.resolved.map((item) => (
                      <li key={item.finding_id}>
                        [{item.severity}] {item.file_path}:{item.line_number || 1} — {item.title}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 style={{ fontSize: '13px', margin: '0 0 8px' }}>
                    Newly Introduced Diagnostics ({comparison.diagnostic_delta.newly_introduced.length})
                  </h3>
                  <ul className="mono" style={{ margin: 0, paddingLeft: '18px', fontSize: '12px' }}>
                    {comparison.diagnostic_delta.newly_introduced.map((item) => (
                      <li key={item.finding_id}>
                        [{item.severity}] {item.file_path}:{item.line_number || 1} — {item.title}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Persisted Run History */}
      <section className="surface">
        <div className="surface-header">
          <h2>Persisted Execution History ({runs.length} runs in SQLite)</h2>
        </div>

        {runs.length === 0 ? (
          <p className="muted">No runs recorded yet. Start an inspection to populate history.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Repository</th>
                  <th>Fingerprint</th>
                  <th>Diag / Sec</th>
                  <th>Tests</th>
                  <th>Duration / Saved</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr
                    key={r.run_id}
                    style={
                      r.run_id === activeRunId
                        ? { background: 'var(--accent-soft)' }
                        : undefined
                    }
                  >
                    <td className="mono" style={{ fontSize: '12px' }}>
                      <div>{r.run_id}</div>
                      <div className="muted" style={{ fontSize: '11px' }}>
                        {r.created_at}
                      </div>
                      {r.reproduced_from_run_id && (
                        <span className="badge badge-neutral">
                          repro of {r.reproduced_from_run_id.slice(-8)}
                        </span>
                      )}
                    </td>
                    <td>
                      <strong>{r.repo_name}</strong>
                      <div className="mono muted" style={{ fontSize: '11px' }}>
                        {r.total_files} files
                      </div>
                    </td>
                    <td className="mono" style={{ fontSize: '11.5px' }}>
                      {r.project_fingerprint.slice(0, 12)}
                    </td>
                    <td className="mono">
                      {r.diagnostic_count}D / {r.security_count}S
                    </td>
                    <td className="mono" style={{ fontSize: '12px' }}>
                      {r.tests_executed
                        ? `${r.tests_passed}P / ${r.tests_failed}F / ${r.tests_errors}E`
                        : 'Not run'}
                    </td>
                    <td className="mono" style={{ fontSize: '12px' }}>
                      {r.actual_duration_ms.toFixed(0)}ms · saved {r.estimated_saved_minutes.toFixed(1)}m
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => onSelectRun(r.run_id)}
                          disabled={isBusy}
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => onReproduceRun(r.run_id)}
                          disabled={isBusy}
                        >
                          Reproduce
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => onDeleteRun(r.run_id)}
                          disabled={isBusy}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
