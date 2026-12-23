import React, { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { DiagnosticsPanel } from './components/DiagnosticsPanel';
import { HistoryPanel } from './components/HistoryPanel';
import { OverviewPanel } from './components/OverviewPanel';
import { RepoSelector } from './components/RepoSelector';
import { ReportsPanel } from './components/ReportsPanel';
import { SecurityPanel } from './components/SecurityPanel';
import { TestLabPanel } from './components/TestLabPanel';
import { TimeSavingsPanel } from './components/TimeSavingsPanel';
import type { HealthResponse, ManualBaselineConfig, RunRecord, RunSummary } from './types';

type TabKey =
  | 'overview'
  | 'diagnostics'
  | 'security'
  | 'tests'
  | 'time'
  | 'reports'
  | 'history';

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [activeRun, setActiveRun] = useState<RunRecord | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [repoPath, setRepoPath] = useState<string>('');
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [busyLabel, setBusyLabel] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const refreshMetaAndHistory = useCallback(async () => {
    const [h, list] = await Promise.all([api.getHealth(), api.listRuns(100)]);
    setHealth(h);
    setRuns(list);
    return { h, list };
  }, []);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const { h, list } = await refreshMetaAndHistory();
        if (!mounted) return;
        if (list.length > 0) {
          const latest = await api.getRun(list[0].run_id);
          if (mounted) {
            setActiveRun(latest);
            setRepoPath(latest.repo_path);
          }
        } else if (h.presets.length > 0) {
          setRepoPath(h.presets[0].path);
        }
      } catch (err) {
        if (mounted) {
          setErrorMsg(err instanceof Error ? err.message : 'Unable to connect to PROJECT FORGE backend');
        }
      }
    })();
    return () => {
      mounted = false;
    };
  }, [refreshMetaAndHistory]);

  const handleStartRun = async (path: string) => {
    setErrorMsg(null);
    setIsBusy(true);
    setBusyLabel(`Inspecting ${path}…`);
    try {
      const record = await api.startRun(path);
      setActiveRun(record);
      setRepoPath(record.repo_path);
      setActiveTab('overview');
      await refreshMetaAndHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Inspection failed');
    } finally {
      setIsBusy(false);
      setBusyLabel('');
    }
  };

  const handleSelectRun = async (runId: string) => {
    setErrorMsg(null);
    setIsBusy(true);
    setBusyLabel(`Loading run ${runId}…`);
    try {
      const record = await api.getRun(runId);
      setActiveRun(record);
      setRepoPath(record.repo_path);
      setActiveTab('overview');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load run');
    } finally {
      setIsBusy(false);
      setBusyLabel('');
    }
  };

  const handleExecuteTests = async (opts: {
    confirmed: boolean;
    selectedNodeIds?: string[];
    timeoutSeconds: number;
  }) => {
    if (!activeRun) return;
    setErrorMsg(null);
    setIsBusy(true);
    setBusyLabel('Running repository test suite in controlled subprocess…');
    try {
      const updated = await api.executeTests(activeRun.run_id, {
        user_confirmed_test_execution: opts.confirmed,
        selected_node_ids: opts.selectedNodeIds || [],
        timeout_seconds: opts.timeoutSeconds,
      });
      setActiveRun(updated);
      await refreshMetaAndHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Test execution failed');
    } finally {
      setIsBusy(false);
      setBusyLabel('');
    }
  };

  const handleReproduceRun = async (runId: string) => {
    setErrorMsg(null);
    setIsBusy(true);
    setBusyLabel(`Reproducing run ${runId}…`);
    try {
      const repro = await api.reproduceRun(runId);
      setActiveRun(repro);
      setRepoPath(repro.repo_path);
      await refreshMetaAndHistory();
      setActiveTab('overview');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to reproduce run');
    } finally {
      setIsBusy(false);
      setBusyLabel('');
    }
  };

  const handleDeleteRun = async (runId: string) => {
    setErrorMsg(null);
    setIsBusy(true);
    try {
      await api.deleteRun(runId);
      const { list } = await refreshMetaAndHistory();
      if (activeRun?.run_id === runId) {
        if (list.length > 0) {
          const nextRun = await api.getRun(list[0].run_id);
          setActiveRun(nextRun);
        } else {
          setActiveRun(null);
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to delete run');
    } finally {
      setIsBusy(false);
    }
  };

  const handleSaveBaseline = async (baseline: ManualBaselineConfig) => {
    if (!activeRun) return;
    setErrorMsg(null);
    setIsBusy(true);
    setBusyLabel('Recalculating time-savings baseline…');
    try {
      const updated = await api.updateRunBaseline(activeRun.run_id, baseline, true);
      setActiveRun(updated);
      await refreshMetaAndHistory();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to update baseline');
    } finally {
      setIsBusy(false);
      setBusyLabel('');
    }
  };

  const navItems: { key: TabKey; label: string; count?: string | number }[] = [
    { key: 'overview', label: 'Project Overview' },
    {
      key: 'diagnostics',
      label: 'Code Diagnostics',
      count: activeRun ? activeRun.diagnostics.length : undefined,
    },
    {
      key: 'security',
      label: 'Security Inspection',
      count: activeRun ? activeRun.security_findings.length : undefined,
    },
    {
      key: 'tests',
      label: 'Testing Laboratory',
      count: activeRun
        ? activeRun.test_result.executed
          ? `${activeRun.test_result.passed}/${activeRun.test_result.total_run}`
          : activeRun.test_result.discovered_test_count
        : undefined,
    },
    {
      key: 'time',
      label: 'Time Savings',
      count: activeRun
        ? `${activeRun.time_savings.estimated_time_saved_minutes.toFixed(0)}m`
        : undefined,
    },
    {
      key: 'reports',
      label: 'Reports & Exports',
      count: activeRun ? Object.keys(activeRun.reports).length : undefined,
    },
    { key: 'history', label: 'History & Compare', count: runs.length },
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand-block">
          <div className="brand-mark">
            <div className="brand-glyph">PF</div>
            <div>
              <p className="brand-title">PROJECT FORGE</p>
              <p className="brand-sub">v{health?.version || '1.0.0'} · Local-First</p>
            </div>
          </div>
        </div>

        <div className="nav-section-label">Engineering Modules</div>
        <nav className="nav-list">
          {navItems.map((item) => (
            <button
              key={item.key}
              id={`nav-${item.key}`}
              type="button"
              className={`nav-item ${activeTab === item.key ? 'active' : ''}`}
              onClick={() => setActiveTab(item.key)}
            >
              <span>{item.label}</span>
              {item.count !== undefined && <span className="nav-count">{item.count}</span>}
            </button>
          ))}
        </nav>

        {health && (
          <div className="sidebar-footer">
            <div>
              <strong>{health.stats.total_runs}</strong> runs persisted
            </div>
            <div>
              <strong>{health.stats.total_saved_minutes.toFixed(1)} min</strong> cumulative est. saved
            </div>
            <div className="mono" style={{ fontSize: '10.5px', wordBreak: 'break-all' }}>
              DB: {health.db_path}
            </div>
          </div>
        )}
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-title-group">
            <h1>
              {activeRun
                ? `${activeRun.repo_name}`
                : 'PROJECT FORGE — Software Engineering Workbench'}
            </h1>
            <div className="topbar-meta">
              {activeRun ? (
                <>
                  <span>Run: {activeRun.run_id}</span>
                  <span>FP: {activeRun.project_fingerprint.slice(0, 12)}</span>
                  <span>{activeRun.completed_at}</span>
                </>
              ) : (
                <span>No repository inspected yet. Choose a local repository below.</span>
              )}
            </div>
          </div>

          <div className="topbar-actions">
            {activeRun && (
              <>
                <button
                  id="reproduce-active-btn"
                  type="button"
                  className="btn btn-sm"
                  disabled={isBusy}
                  onClick={() => handleReproduceRun(activeRun.run_id)}
                >
                  Reproduce Run
                </button>
                <a
                  className="btn btn-sm"
                  href={api.exportJsonUrl(activeRun.run_id)}
                  download
                >
                  Export JSON
                </a>
              </>
            )}
          </div>
        </header>

        <main className="workspace-content">
          {errorMsg && (
            <div className="banner banner-error" role="alert">
              <strong>Operation Error</strong>
              <span>{errorMsg}</span>
            </div>
          )}

          {isBusy && busyLabel && (
            <div className="banner banner-info" role="status">
              <strong>Working…</strong>
              <span>{busyLabel}</span>
            </div>
          )}

          <RepoSelector
            repoPath={repoPath}
            onRepoPathChange={setRepoPath}
            presets={health?.presets || []}
            isRunning={isBusy}
            onStartRun={handleStartRun}
          />

          {activeTab === 'history' ? (
            <HistoryPanel
              runs={runs}
              activeRunId={activeRun?.run_id || null}
              isBusy={isBusy}
              onSelectRun={handleSelectRun}
              onReproduceRun={handleReproduceRun}
              onDeleteRun={handleDeleteRun}
            />
          ) : !activeRun ? (
            <section className="surface">
              <h2>Ready to Inspect</h2>
              <p className="secondary">
                Enter a local repository path or click one of the detected preset repositories above
                to run a full analysis cycle.
              </p>
            </section>
          ) : (
            <>
              {activeTab === 'overview' && (
                <OverviewPanel
                  run={activeRun}
                  onNavigateTab={(tab) => setActiveTab(tab as TabKey)}
                />
              )}
              {activeTab === 'diagnostics' && (
                <DiagnosticsPanel findings={activeRun.diagnostics} />
              )}
              {activeTab === 'security' && (
                <SecurityPanel
                  findings={activeRun.security_findings}
                  disclaimer={activeRun.security_disclaimer}
                />
              )}
              {activeTab === 'tests' && (
                <TestLabPanel
                  runId={activeRun.run_id}
                  testResult={activeRun.test_result}
                  isExecuting={isBusy}
                  onExecuteTests={handleExecuteTests}
                />
              )}
              {activeTab === 'time' && (
                <TimeSavingsPanel
                  report={activeRun.time_savings}
                  isSaving={isBusy}
                  onSaveBaseline={handleSaveBaseline}
                />
              )}
              {activeTab === 'reports' && <ReportsPanel run={activeRun} />}
            </>
          )}
        </main>
      </div>
    </div>
  );
};

export default App;
