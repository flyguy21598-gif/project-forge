import React, { useMemo, useState } from 'react';
import type { SecurityFinding } from '../types';

interface SecurityPanelProps {
  findings: SecurityFinding[];
  disclaimer: string;
}

export const SecurityPanel: React.FC<SecurityPanelProps> = ({ findings, disclaimer }) => {
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [classFilter, setClassFilter] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return findings.filter((f) => {
      if (severityFilter !== 'all' && f.severity !== severityFilter) return false;
      if (classFilter !== 'all' && f.classification !== classFilter) return false;
      if (
        q &&
        !`${f.title} ${f.file_path} ${f.category} ${f.cwe || ''} ${f.explanation}`
          .toLowerCase()
          .includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [findings, severityFilter, classFilter, search]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div className="banner banner-warn">
        <strong>Static Security Inspection Scope Disclaimer</strong>
        <span>{disclaimer}</span>
      </div>

      <section className="surface">
        <div className="surface-header">
          <h2>Security Indicators &amp; Advisories ({filtered.length} of {findings.length})</h2>
        </div>

        <div className="filter-bar">
          <input
            id="sec-search-input"
            type="text"
            className="input"
            style={{ flex: '1 1 240px' }}
            placeholder="Filter by file, CWE, category, or rule…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            id="sec-severity-select"
            className="select"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            id="sec-class-select"
            className="select"
            value={classFilter}
            onChange={(e) => setClassFilter(e.target.value)}
          >
            <option value="all">All Classifications</option>
            <option value="static_indicator">Static Indicator</option>
            <option value="verified_configuration_defect">Verified Config Defect</option>
            <option value="advisory_match">Advisory Match (CVE)</option>
          </select>
        </div>

        {filtered.length === 0 ? (
          <div className="banner banner-pass">
            No static security indicators match the current filter.
          </div>
        ) : (
          <div className="finding-list">
            {filtered.map((s) => {
              const isOpen = !!expanded[s.finding_id];
              return (
                <article key={s.finding_id} className="finding-card">
                  <button
                    type="button"
                    className="finding-summary"
                    onClick={() =>
                      setExpanded((prev) => ({ ...prev, [s.finding_id]: !prev[s.finding_id] }))
                    }
                    aria-expanded={isOpen}
                  >
                    <div>
                      <div className="finding-title-row">
                        <span className={`badge badge-${s.severity}`}>{s.severity}</span>
                        <span className="badge badge-neutral">{s.classification}</span>
                        {s.cwe && <span className="badge badge-neutral">{s.cwe}</span>}
                        <span className="finding-title">{s.title}</span>
                      </div>
                      <div className="finding-loc">
                        {s.file_path}
                        {s.line_number ? `:${s.line_number}` : ''} · {s.category} · {s.rule_id}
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
                        <span>{s.explanation}</span>
                      </div>
                      <div className="finding-field full">
                        <span className="finding-field-label">Redacted Static Evidence</span>
                        <pre className="code-block">{s.evidence}</pre>
                      </div>
                      <div className="finding-field">
                        <span className="finding-field-label">OWASP / CWE Reference</span>
                        <span>
                          {s.cwe || 'N/A'} {s.owasp ? `· ${s.owasp}` : ''}
                        </span>
                      </div>
                      <div className="finding-field">
                        <span className="finding-field-label">Reproduction / Review</span>
                        <span>{s.reproduction}</span>
                      </div>
                      <div className="finding-field">
                        <span className="finding-field-label">Suggested Remediation</span>
                        <span>{s.suggested_fix}</span>
                      </div>
                      <div className="finding-field">
                        <span className="finding-field-label">Verification Method</span>
                        <span>{s.verification_method}</span>
                      </div>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};
