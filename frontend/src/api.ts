import type {
  AnalysisConfig,
  BrowseResponse,
  HealthResponse,
  ManualBaselineConfig,
  RunComparison,
  RunRecord,
  RunSummary,
} from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    const rawText = await res.text();
    if (rawText) {
      try {
        const errBody = JSON.parse(rawText);
        if (typeof errBody.detail === 'string') {
          detail = errBody.detail;
        } else if (errBody.detail) {
          detail = JSON.stringify(errBody.detail);
        } else {
          detail = rawText.slice(0, 300);
        }
      } catch {
        detail = rawText.slice(0, 300);
      }
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/api/health');
  },

  browseDirectory(path?: string): Promise<BrowseResponse> {
    const query = path ? `?path=${encodeURIComponent(path)}` : '';
    return requestJson<BrowseResponse>(`/api/filesystem/browse${query}`);
  },

  listRuns(limit = 100): Promise<RunSummary[]> {
    return requestJson<RunSummary[]>(`/api/runs?limit=${limit}`);
  },

  getRun(runId: string): Promise<RunRecord> {
    return requestJson<RunRecord>(`/api/runs/${encodeURIComponent(runId)}`);
  },

  startRun(repoPath: string, config?: Partial<AnalysisConfig>): Promise<RunRecord> {
    return requestJson<RunRecord>('/api/runs', {
      method: 'POST',
      body: JSON.stringify({
        repo_path: repoPath,
        ...(config ? { config } : {}),
      }),
    });
  },

  deleteRun(runId: string): Promise<{ deleted: boolean; run_id: string }> {
    return requestJson<{ deleted: boolean; run_id: string }>(
      `/api/runs/${encodeURIComponent(runId)}`,
      { method: 'DELETE' }
    );
  },

  executeTests(
    runId: string,
    payload: {
      user_confirmed_test_execution: boolean;
      selected_node_ids?: string[];
      timeout_seconds?: number;
      create_new_run?: boolean;
    }
  ): Promise<RunRecord> {
    return requestJson<RunRecord>(`/api/runs/${encodeURIComponent(runId)}/tests`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  reproduceRun(runId: string): Promise<RunRecord> {
    return requestJson<RunRecord>(`/api/runs/${encodeURIComponent(runId)}/reproduce`, {
      method: 'POST',
      body: JSON.stringify({}),
    });
  },

  updateRunBaseline(
    runId: string,
    manualBaseline: ManualBaselineConfig,
    saveAsDefault = true
  ): Promise<RunRecord> {
    return requestJson<RunRecord>(`/api/runs/${encodeURIComponent(runId)}/baseline`, {
      method: 'PUT',
      body: JSON.stringify({
        manual_baseline: manualBaseline,
        save_as_default: saveAsDefault,
      }),
    });
  },

  compareRuns(baseRunId: string, targetRunId: string): Promise<RunComparison> {
    return requestJson<RunComparison>(
      `/api/compare?base_run_id=${encodeURIComponent(baseRunId)}&target_run_id=${encodeURIComponent(targetRunId)}`
    );
  },

  async compareRunsMarkdown(baseRunId: string, targetRunId: string): Promise<string> {
    const res = await fetch(
      `/api/compare/markdown?base_run_id=${encodeURIComponent(baseRunId)}&target_run_id=${encodeURIComponent(targetRunId)}`
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return await res.text();
  },

  badgeSvgUrl(runId: string): string {
    return `/api/runs/${encodeURIComponent(runId)}/badge.svg`;
  },

  exportJsonUrl(runId: string): string {
    return `/api/runs/${encodeURIComponent(runId)}/export/json`;
  },

  exportSarifUrl(runId: string): string {
    return `/api/runs/${encodeURIComponent(runId)}/export/sarif`;
  },

  exportHtmlUrl(runId: string, download = true): string {
    return `/api/runs/${encodeURIComponent(runId)}/export/html?download=${download ? 'true' : 'false'}`;
  },

  exportCsvUrl(
    runId: string,
    dataset: 'diagnostics' | 'security' | 'tests' | 'inventory' | 'operations'
  ): string {
    return `/api/runs/${encodeURIComponent(runId)}/export/csv?dataset=${dataset}`;
  },

  reportDownloadUrl(runId: string, filename: string): string {
    return `/api/runs/${encodeURIComponent(runId)}/reports/${encodeURIComponent(filename)}?download=true`;
  },
};
