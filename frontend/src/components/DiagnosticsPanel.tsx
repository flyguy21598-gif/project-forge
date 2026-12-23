import React, { useMemo, useState } from 'react';
import type { DiagnosticFinding } from '../types';

interface DiagnosticsPanelProps {
  findings: DiagnosticFinding[];
}

export const DiagnosticsPanel: React.FC<DiagnosticsPanelProps> = ({ findings }) => {
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const categories = useMemo(
    () => Array.from(new Set(findings.map((f) => f.category))).sort(),
    [findings]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return findings.filter((f) => {
      if (severityFilter !== 'all' && f.severity !== severityFilter) return false;
      if (categoryFilter !== 'all' && f.category !== categoryFilter) return false;
      if (
        q &&
        !`${f.title} ${f.file_path} ${f.explanation} ${f.rule_id}`.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [findings, severityFilter, categoryFilter, search]);

  const toggle = (id: string) =>
    setExpanded((prev) => ({ ...prev, [id]: !prev[id] }));

  return (
    <section className="surface">
      <div className="surface-header">
        <div>
          <h2>Automated Code Diagnostics ({filtered.length} of {findings.length})</h2>
          <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
            Every finding includes file location, severity, evidence status (confirmed vs static indicator),
            explanation, reproduction instructions, suggested correction, and verification method.
          </p>
        </div>
      </div>

      <div className="filter-bar">
        <input
          id="diag-search-input"
          type="text"
          className="input"
          style={{ flex: '1 1 240px' }}
          placeholder="Filter by file path, rule ID, or message…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select
          id="diag-severity-select"
          className="select"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
        >
          <option value="all">All Severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
          <option value="info">Info</option>
        </select>
        <select
          id="diag-category-select"
          className="select"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
        >
          <option value="all">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="banner banner-pass">
          No diagnostic findings match the active filter criteria.
        </div>
      ) : (
        <div className="finding-list">
          {filtered.map((f) => {
            const isOpen = !!expanded[f.finding_id];
            return (
              <article key={f.finding_id} className="finding-card">
                <button
                  type="button"
                  className="finding-summary"
                  onClick={() => toggle(f.finding_id)}
                  aria-expanded={isOpen}
                >
                  <div>
                    <div className="finding-title-row">
                      <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                      <span className="badge badge-neutral">{f.category}</span>
                      <span className="badge badge-neutral">{f.evidence_status}</span>
                      <span className="finding-title">{f.title}</span>
                    </div>
                    <div className="finding-loc">
                      {f.file_path}
                      {f.line_number ? `:${f.line_number}` : ''} · {f.rule_id}
                    </div>
                  </div>
                  <span className="mono muted" style={{ fontSize: '12px' }}>
                    {isOpen ? 'Hide' : 'Details'}
                  </span>
                </button>

                {isOpen && (
                  <div className="finding-body">
                    <div className="finding-field full">
                      <span className="finding-field-label">Explanation</span>
                      <span>{f.explanation}</span>
                    </div>
                    <div className="finding-field full">
                      <span className="finding-field-label">Observed Evidence</span>
                      <pre className="code-block">{f.evidence || '(No snippet captured)'}</pre>
                    </div>
                    <div className="finding-field">
                      <span className="finding-field-label">Reproduction Instructions</span>
                      <span className="mono" style={{ fontSize: '12.5px' }}>{f.reproduction}</span>
                    </div>
                    <div className="finding-field">
                      <span className="finding-field-label">Suggested Correction</span>
                      <span>{f.suggested_fix}</span>
                    </div>
                    <div className="finding-field full">
                      <span className="finding-field-label">Verification Method</span>
                      <span>{f.verification_method}</span>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
};
