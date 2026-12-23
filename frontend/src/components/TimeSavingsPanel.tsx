import React, { useEffect, useState } from 'react';
import type { ManualBaselineConfig, TimeSavingsReport } from '../types';

interface TimeSavingsPanelProps {
  report: TimeSavingsReport;
  isSaving: boolean;
  onSaveBaseline: (baseline: ManualBaselineConfig) => void;
}

const BASELINE_FIELDS: { key: keyof ManualBaselineConfig; label: string }[] = [
  { key: 'repository_inventory_base_min', label: 'Repository Inventory — Base (min)' },
  { key: 'repository_inventory_per_10_files_min', label: 'Repository Inventory — Per 10 Files (min)' },
  { key: 'code_diagnostics_base_min', label: 'Code Diagnostics — Base (min)' },
  { key: 'code_diagnostics_per_10_files_min', label: 'Code Diagnostics — Per 10 Files (min)' },
  { key: 'security_inspection_base_min', label: 'Security Inspection — Base (min)' },
  { key: 'security_inspection_per_10_files_min', label: 'Security Inspection — Per 10 Files (min)' },
  { key: 'test_lab_base_min', label: 'Testing Laboratory — Base (min)' },
  { key: 'documentation_generation_base_min', label: 'Documentation Generation — Base (min)' },
  { key: 'reproducibility_export_base_min', label: 'Reproducibility & Export — Base (min)' },
];

export const TimeSavingsPanel: React.FC<TimeSavingsPanelProps> = ({
  report,
  isSaving,
  onSaveBaseline,
}) => {
  const [draft, setDraft] = useState<ManualBaselineConfig>(report.baseline_config);

  useEffect(() => {
    setDraft(report.baseline_config);
  }, [report.baseline_config]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSaveBaseline(draft);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Actual Measured Time</div>
          <div className="kpi-value">{report.total_actual_ms.toFixed(1)} ms</div>
          <div className="kpi-sub">{report.total_actual_minutes.toFixed(4)} minutes wall-clock</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Documented Manual Baseline</div>
          <div className="kpi-value">{report.total_manual_baseline_minutes.toFixed(2)} m</div>
          <div className="kpi-sub">User-adjustable comparison baseline</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Estimated Time Saved</div>
          <div className="kpi-value" style={{ color: 'var(--sev-pass)' }}>
            {report.estimated_time_saved_minutes.toFixed(2)} m
          </div>
          <div className="kpi-sub">Manual baseline − actual execution time</div>
        </div>
      </div>

      <div className="banner banner-info">
        <strong>Measurement Methodology</strong>
        <span>{report.methodology_note}</span>
      </div>

      <section className="surface">
        <div className="surface-header">
          <h2>Recorded Operation Telemetry</h2>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Operation</th>
                <th>Actual (ms)</th>
                <th>Files</th>
                <th>Findings</th>
                <th>Tests</th>
                <th>Baseline Formula</th>
                <th>Manual (min)</th>
                <th>Est. Saved (min)</th>
              </tr>
            </thead>
            <tbody>
              {report.operations.map((op) => (
                <tr key={op.operation_name}>
                  <td className="mono" style={{ fontWeight: 600 }}>{op.operation_name}</td>
                  <td className="mono">{op.duration_ms.toFixed(2)}</td>
                  <td className="mono">{op.files_examined}</td>
                  <td className="mono">{op.findings_produced}</td>
                  <td className="mono">{op.tests_executed}</td>
                  <td style={{ fontSize: '12px' }}>{op.baseline_formula}</td>
                  <td className="mono">{op.manual_baseline_minutes.toFixed(2)}</td>
                  <td className="mono" style={{ fontWeight: 600, color: 'var(--sev-pass)' }}>
                    {op.estimated_saved_minutes.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="surface">
        <div className="surface-header">
          <div>
            <h2>Adjust Manual Engineering Baseline</h2>
            <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
              Customize baseline minutes to reflect your team’s manual review cadence. Updating
              recalculates this run and persists your new defaults in SQLite.
            </p>
          </div>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="form-grid" style={{ marginBottom: '16px' }}>
            {BASELINE_FIELDS.map(({ key, label }) => (
              <div key={key} className="form-field">
                <label htmlFor={`baseline-${key}`}>{label}</label>
                <input
                  id={`baseline-${key}`}
                  type="number"
                  step="0.5"
                  min="0"
                  max="480"
                  className="input input-mono"
                  value={draft[key]}
                  onChange={(e) =>
                    setDraft((prev) => ({
                      ...prev,
                      [key]: Math.max(0, Number(e.target.value) || 0),
                    }))
                  }
                />
              </div>
            ))}
          </div>
          <button
            id="save-baseline-btn"
            type="submit"
            className="btn btn-primary"
            disabled={isSaving}
          >
            {isSaving ? 'Recalculating…' : 'Recalculate & Save Baseline'}
          </button>
        </form>
      </section>
    </div>
  );
};
