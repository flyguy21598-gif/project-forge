import React, { useState } from 'react';
import { api } from '../api';
import type { BrowseResponse, PresetRepo } from '../types';

interface RepoSelectorProps {
  repoPath: string;
  onRepoPathChange: (path: string) => void;
  presets: PresetRepo[];
  isRunning: boolean;
  onStartRun: (path: string) => void;
}

export const RepoSelector: React.FC<RepoSelectorProps> = ({
  repoPath,
  onRepoPathChange,
  presets,
  isRunning,
  onStartRun,
}) => {
  const [browseOpen, setBrowseOpen] = useState(false);
  const [browseData, setBrowseData] = useState<BrowseResponse | null>(null);
  const [browseError, setBrowseError] = useState<string | null>(null);
  const [loadingDir, setLoadingDir] = useState(false);

  const openBrowser = async (startPath?: string) => {
    setBrowseOpen(true);
    setLoadingDir(true);
    setBrowseError(null);
    try {
      const data = await api.browseDirectory(startPath || repoPath || undefined);
      setBrowseData(data);
    } catch (err) {
      setBrowseError(err instanceof Error ? err.message : 'Unable to browse directory');
    } finally {
      setLoadingDir(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (repoPath.trim()) {
      onStartRun(repoPath.trim());
    }
  };

  return (
    <section className="surface" aria-label="Repository selection">
      <div className="surface-header">
        <div>
          <h2>Inspect Local Repository</h2>
          <p className="secondary" style={{ margin: '3px 0 0', fontSize: '13px' }}>
            Select any local software directory to run repository intelligence, code diagnostics,
            static security inspection, test discovery, and documentation generation.
          </p>
        </div>
      </div>

      <form
        onSubmit={handleSubmit}
        style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}
      >
        <input
          id="repo-path-input"
          type="text"
          className="input input-mono"
          style={{ flex: '1 1 380px' }}
          placeholder="/path/to/local/repository"
          value={repoPath}
          onChange={(e) => onRepoPathChange(e.target.value)}
          disabled={isRunning}
        />
        <button
          id="browse-repo-btn"
          type="button"
          className="btn"
          onClick={() => openBrowser()}
          disabled={isRunning}
        >
          Browse Directory
        </button>
        <button
          id="start-inspection-btn"
          type="submit"
          className="btn btn-primary"
          disabled={isRunning || !repoPath.trim()}
        >
          {isRunning ? 'Inspecting Repository…' : 'Start Inspection'}
        </button>
      </form>

      {presets.length > 0 && (
        <div className="preset-grid">
          {presets.map((preset) => (
            <button
              key={preset.path}
              type="button"
              className="preset-btn"
              disabled={isRunning}
              onClick={() => {
                onRepoPathChange(preset.path);
                onStartRun(preset.path);
              }}
            >
              <strong>{preset.name}</strong>
              <span className="mono" style={{ fontSize: '11.5px', wordBreak: 'break-all' }}>
                {preset.path}
              </span>
              <span>{preset.description}</span>
            </button>
          ))}
        </div>
      )}

      {browseOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Directory browser">
          <div className="modal-card">
            <div className="modal-header">
              <strong>Select Local Directory</strong>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setBrowseOpen(false)}
              >
                Close
              </button>
            </div>
            <div className="modal-body">
              {browseError && <div className="banner banner-error">{browseError}</div>}
              {browseData && (
                <>
                  <div
                    className="mono"
                    style={{
                      fontSize: '12px',
                      padding: '8px 10px',
                      background: 'var(--bg-subtle)',
                      borderRadius: '6px',
                      marginBottom: '10px',
                      wordBreak: 'break-all',
                    }}
                  >
                    {browseData.current_path}
                  </div>
                  {browseData.parent_path && (
                    <button
                      type="button"
                      className="dir-row"
                      onClick={() => openBrowser(browseData.parent_path!)}
                      disabled={loadingDir}
                    >
                      <span>.. (Parent Directory)</span>
                    </button>
                  )}
                  {browseData.directories.map((dir) => (
                    <button
                      key={dir.path}
                      type="button"
                      className="dir-row"
                      onClick={() => openBrowser(dir.path)}
                      disabled={loadingDir}
                    >
                      <span>{dir.name}/</span>
                      {dir.is_repo_hint && <span className="badge badge-pass">Repo</span>}
                    </button>
                  ))}
                  {browseData.directories.length === 0 && (
                    <p className="muted" style={{ fontSize: '13px' }}>
                      No subdirectories inside this folder.
                    </p>
                  )}
                </>
              )}
              {loadingDir && <p className="muted">Loading directory listing…</p>}
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn"
                onClick={() => setBrowseOpen(false)}
              >
                Cancel
              </button>
              <button
                id="confirm-browse-dir-btn"
                type="button"
                className="btn btn-primary"
                disabled={!browseData}
                onClick={() => {
                  if (browseData) {
                    onRepoPathChange(browseData.current_path);
                    setBrowseOpen(false);
                  }
                }}
              >
                Use Current Directory
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
