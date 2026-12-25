import React, { useEffect, useState } from 'react';
import { api } from '../api';
import type { RunRecord } from '../types';

interface ReportsPanelProps {
  run: RunRecord;
}

export const ReportsPanel: React.FC<ReportsPanelProps> = ({ run }) => {
  const reportNames = Object.keys(run.reports);
  const [selected, setSelected] = useState<string>(reportNames[0] || '');

  useEffect(() => {
    if (reportNames.length > 0 && !reportNames.includes(selected)) {
      setSelected(reportNames[0]);
    }
  }, [run.run_id, reportNames, selected]);

  const activeReport = selected ? run.reports[selected] : undefined;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
      {/* Export Actions */}
      <section className="surface">
        <div className="surface-header">
          <div>
            <h2>Machine-Readable Exports &amp; Checksums</h2>
            <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
              Download the complete reproducible JSON manifest or structured CSV datasets directly
              from the backend.
            </p>
          </div>
        </div>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <a
            id="export-json-link"
            className="btn btn-primary"
            href={api.exportJsonUrl(run.run_id)}
            download
          >
            Export Full Run (JSON)
          </a>
          <a
            id="export-sarif-link"
            className="btn"
            href={api.exportSarifUrl(run.run_id)}
            download
          >
            Export SARIF 2.1.0 (GitHub Code Scanning)
          </a>
          <a
            id="export-html-link"
            className="btn"
            href={api.exportHtmlUrl(run.run_id, true)}
            download
          >
            Export Offline HTML Report
          </a>
          <a
            id="export-badge-link"
            className="btn"
            href={api.badgeSvgUrl(run.run_id)}
            download={`${run.repo_name}-health-badge.svg`}
          >
            Download Health Badge (SVG)
          </a>
          <a
            id="export-csv-diagnostics"
            className="btn"
            href={api.exportCsvUrl(run.run_id, 'diagnostics')}
            download
          >
            Diagnostics CSV
          </a>
          <a
            id="export-csv-security"
            className="btn"
            href={api.exportCsvUrl(run.run_id, 'security')}
            download
          >
            Security CSV
          </a>
          <a
            id="export-csv-tests"
            className="btn"
            href={api.exportCsvUrl(run.run_id, 'tests')}
            download
          >
            Test Results CSV
          </a>
          <a
            id="export-csv-inventory"
            className="btn"
            href={api.exportCsvUrl(run.run_id, 'inventory')}
            download
          >
            Inventory CSV
          </a>
          <a
            id="export-csv-operations"
            className="btn"
            href={api.exportCsvUrl(run.run_id, 'operations')}
            download
          >
            Time Savings CSV
          </a>
        </div>
      </section>

      {/* Generated Markdown Reports */}
      <section className="surface">
        <div className="surface-header">
          <h2>Generated Documentation Suite ({reportNames.length} Reports)</h2>
          {activeReport && (
            <a
              className="btn btn-sm"
              href={api.reportDownloadUrl(run.run_id, activeReport.filename)}
              download
            >
              Download {activeReport.filename}
            </a>
          )}
        </div>

        {reportNames.length === 0 ? (
          <p className="muted">Report generation was disabled for this run.</p>
        ) : (
          <div className="report-layout">
            <div className="report-list">
              {reportNames.map((name) => {
                const rep = run.reports[name];
                return (
                  <button
                    key={name}
                    type="button"
                    className={`report-tab ${selected === name ? 'active' : ''}`}
                    onClick={() => setSelected(name)}
                  >
                    <div className="mono" style={{ fontWeight: 600, fontSize: '12.5px' }}>
                      {rep.filename}
                    </div>
                    <div className="muted" style={{ fontSize: '11.5px', marginTop: '2px' }}>
                      {rep.title} · {rep.size_bytes.toLocaleString()} B
                    </div>
                    <div className="mono muted" style={{ fontSize: '10.5px', marginTop: '3px' }}>
                      sha256:{rep.sha256.slice(0, 12)}
                    </div>
                  </button>
                );
              })}
            </div>

            <div>
              {activeReport && (
                <>
                  <div
                    className="mono muted"
                    style={{ fontSize: '11.5px', marginBottom: '8px', wordBreak: 'break-all' }}
                  >
                    SHA-256: {activeReport.sha256} · Generated: {activeReport.generated_at}
                  </div>
                  <pre className="report-preview">{activeReport.content}</pre>
                </>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Execution Log */}
      <section className="surface">
        <div className="surface-header">
          <h2>Execution Audit Log ({run.execution_log.length} entries)</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Stage</th>
                <th>Level</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {run.execution_log.map((entry, idx) => (
                <tr key={`${entry.timestamp}-${idx}`}>
                  <td className="mono" style={{ fontSize: '11.5px', whiteSpace: 'nowrap' }}>
                    {entry.timestamp}
                  </td>
                  <td className="mono" style={{ fontSize: '12px' }}>{entry.stage}</td>
                  <td>
                    <span className="badge badge-neutral">{entry.level}</span>
                  </td>
                  <td>{entry.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
