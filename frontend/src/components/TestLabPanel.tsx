import React, { useState } from 'react';
import type { TestLabResult } from '../types';

interface TestLabPanelProps {
  runId: string;
  testResult: TestLabResult;
  isExecuting: boolean;
  onExecuteTests: (opts: {
    confirmed: boolean;
    selectedNodeIds?: string[];
    timeoutSeconds: number;
  }) => void;
}

export const TestLabPanel: React.FC<TestLabPanelProps> = ({
  testResult,
  isExecuting,
  onExecuteTests,
}) => {
  const [userConfirmed, setUserConfirmed] = useState(false);
  const [timeoutSec, setTimeoutSec] = useState(testResult.timeout_seconds || 120);
  const [expandedCase, setExpandedCase] = useState<Record<string, boolean>>({});
  const [showConsole, setShowConsole] = useState(false);

  const failedNodeIds = testResult.test_cases
    .filter((tc) => tc.status === 'failed' || tc.status === 'error')
    .map((tc) => tc.node_id);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
      {/* Explicit safety gate & execution controls */}
      <section className="surface">
        <div className="surface-header">
          <div>
            <h2>Automated Testing Laboratory</h2>
            <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
              Discovered frameworks:{' '}
              <strong>{testResult.discovered_frameworks.join(', ') || 'None detected'}</strong> ·{' '}
              {testResult.discovered_test_files.length} test file(s) ·{' '}
              {testResult.discovered_test_count} discovered test function(s)
            </p>
          </div>
        </div>

        <div className="banner banner-warn" style={{ marginBottom: '14px' }}>
          <strong>Controlled Execution Safety Gate</strong>
          <span>{testResult.execution_warning}</span>
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              marginTop: '8px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <input
              id="confirm-test-exec-checkbox"
              type="checkbox"
              checked={userConfirmed}
              onChange={(e) => setUserConfirmed(e.target.checked)}
              disabled={isExecuting}
            />
            I have reviewed this repository and explicitly authorize running its test suite in a
            subprocess with timeout enforcement.
          </label>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px' }}>
            Timeout (s):
            <input
              id="test-timeout-input"
              type="number"
              className="input input-mono"
              style={{ width: '90px' }}
              min={5}
              max={900}
              value={timeoutSec}
              onChange={(e) => setTimeoutSec(Number(e.target.value) || 120)}
              disabled={isExecuting}
            />
          </label>

          <button
            id="run-all-tests-btn"
            type="button"
            className="btn btn-primary"
            disabled={!userConfirmed || isExecuting || testResult.discovered_test_files.length === 0}
            onClick={() => onExecuteTests({ confirmed: userConfirmed, timeoutSeconds: timeoutSec })}
          >
            {isExecuting ? 'Executing Test Suite…' : 'Execute Discovered Tests'}
          </button>

          {failedNodeIds.length > 0 && (
            <button
              id="rerun-failed-tests-btn"
              type="button"
              className="btn"
              disabled={!userConfirmed || isExecuting}
              onClick={() =>
                onExecuteTests({
                  confirmed: userConfirmed,
                  selectedNodeIds: failedNodeIds,
                  timeoutSeconds: timeoutSec,
                })
              }
            >
              Re-Run Failed Tests ({failedNodeIds.length})
            </button>
          )}
        </div>
      </section>

      {/* Execution Results */}
      {testResult.executed ? (
        <section className="surface">
          <div className="surface-header">
            <div>
              <h2>Execution Results ({testResult.framework_used})</h2>
              <div className="mono muted" style={{ fontSize: '12px', marginTop: '3px' }}>
                Command: {testResult.command.join(' ')} · Exit code: {testResult.return_code} ·{' '}
                {testResult.duration_ms.toFixed(1)} ms
              </div>
            </div>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowConsole((s) => !s)}
            >
              {showConsole ? 'Hide Raw Output' : 'Show Raw stdout / stderr'}
            </button>
          </div>

          <div className="kpi-grid" style={{ marginBottom: '16px' }}>
            <div className="kpi-card">
              <div className="kpi-label">Total Executed</div>
              <div className="kpi-value">{testResult.total_run}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Passed</div>
              <div className="kpi-value" style={{ color: 'var(--sev-pass)' }}>
                {testResult.passed}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Failed</div>
              <div className="kpi-value" style={{ color: 'var(--sev-critical)' }}>
                {testResult.failed}
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Errors / Skipped</div>
              <div className="kpi-value">
                {testResult.errors} / {testResult.skipped}
              </div>
            </div>
          </div>

          {Object.keys(testResult.failure_categories).length > 0 && (
            <div style={{ marginBottom: '14px', display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
              <span className="muted" style={{ fontSize: '12px', fontWeight: 600 }}>
                Failure Categories:
              </span>
              {Object.entries(testResult.failure_categories).map(([cat, cnt]) => (
                <span key={cat} className="badge badge-high">
                  {cat}: {cnt}
                </span>
              ))}
            </div>
          )}

          {showConsole && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginBottom: '16px' }}>
              <div>
                <div className="finding-field-label" style={{ marginBottom: '4px' }}>
                  STDOUT
                </div>
                <pre className="code-block">{testResult.stdout || '(empty stdout)'}</pre>
              </div>
              {testResult.stderr && (
                <div>
                  <div className="finding-field-label" style={{ marginBottom: '4px' }}>
                    STDERR
                  </div>
                  <pre className="code-block">{testResult.stderr}</pre>
                </div>
              )}
            </div>
          )}

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Test Case</th>
                  <th>Category</th>
                  <th>Duration</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {testResult.test_cases.map((tc) => {
                  const open = !!expandedCase[tc.node_id];
                  const badgeCls =
                    tc.status === 'passed'
                      ? 'badge-pass'
                      : tc.status === 'skipped'
                        ? 'badge-neutral'
                        : 'badge-critical';
                  return (
                    <React.Fragment key={tc.node_id}>
                      <tr>
                        <td>
                          <span className={`badge ${badgeCls}`}>{tc.status}</span>
                        </td>
                        <td className="mono" style={{ fontSize: '12px' }}>
                          {tc.node_id}
                        </td>
                        <td>
                          {tc.failure_category ? (
                            <span className="badge badge-medium">{tc.failure_category}</span>
                          ) : (
                            <span className="muted">—</span>
                          )}
                        </td>
                        <td className="mono">{tc.duration_ms.toFixed(1)} ms</td>
                        <td>
                          {tc.traceback || tc.message ? (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() =>
                                setExpandedCase((prev) => ({
                                  ...prev,
                                  [tc.node_id]: !prev[tc.node_id],
                                }))
                              }
                            >
                              {open ? 'Hide Trace' : 'Inspect'}
                            </button>
                          ) : (
                            <span className="muted">OK</span>
                          )}
                        </td>
                      </tr>
                      {open && (
                        <tr>
                          <td colSpan={5}>
                            {tc.message && (
                              <div style={{ marginBottom: '6px', fontWeight: 600 }}>
                                {tc.message}
                              </div>
                            )}
                            {tc.traceback && <pre className="code-block">{tc.traceback}</pre>}
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <div className="banner banner-info">
          <strong>Tests have not been executed for this run yet.</strong>
          <span>
            Review the discovered test files below and check the confirmation box above when ready
            to execute.
          </span>
        </div>
      )}

      {/* Discovered files & missing test recommendations */}
      <div className="two-col">
        <section className="surface">
          <div className="surface-header">
            <h2>Discovered Test Files ({testResult.discovered_test_files.length})</h2>
          </div>
          {testResult.discovered_test_files.length === 0 ? (
            <p className="muted">No test files detected in repository.</p>
          ) : (
            <ul className="mono" style={{ margin: 0, paddingLeft: '18px', fontSize: '12.5px' }}>
              {testResult.discovered_test_files.map((tf) => (
                <li key={tf} style={{ marginBottom: '4px' }}>
                  {tf}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="surface">
          <div className="surface-header">
            <h2>Missing Test Recommendations ({testResult.missing_test_recommendations.length})</h2>
          </div>
          {testResult.missing_test_recommendations.length === 0 ? (
            <div className="banner banner-pass">No obvious untested source modules detected.</div>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Source File</th>
                    <th>Suggested Test</th>
                    <th>Untested Symbols</th>
                  </tr>
                </thead>
                <tbody>
                  {testResult.missing_test_recommendations.map((rec) => (
                    <tr key={rec.source_file}>
                      <td className="mono" style={{ fontSize: '12px' }}>{rec.source_file}</td>
                      <td className="mono" style={{ fontSize: '12px' }}>{rec.suggested_test_file}</td>
                      <td>
                        <div style={{ fontSize: '12px' }}>{rec.reason}</div>
                        {rec.untested_symbols.length > 0 && (
                          <div className="mono muted" style={{ fontSize: '11.5px', marginTop: '2px' }}>
                            {rec.untested_symbols.join(', ')}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
