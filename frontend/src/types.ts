export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info';

export interface ManualBaselineConfig {
  repository_inventory_base_min: number;
  repository_inventory_per_10_files_min: number;
  code_diagnostics_base_min: number;
  code_diagnostics_per_10_files_min: number;
  security_inspection_base_min: number;
  security_inspection_per_10_files_min: number;
  test_lab_base_min: number;
  documentation_generation_base_min: number;
  reproducibility_export_base_min: number;
}

export interface AnalysisConfig {
  ignore_dirs: string[];
  max_file_size_bytes: number;
  min_duplicate_lines: number;
  max_function_lines: number;
  max_cyclomatic_complexity: number;
  test_timeout_seconds: number;
  run_tests: boolean;
  user_confirmed_test_execution: boolean;
  selected_test_node_ids: string[];
  generate_reports: boolean;
  manual_baseline: ManualBaselineConfig;
}

export interface LanguageStat {
  language: string;
  file_count: number;
  line_count: number;
  byte_count: number;
  percentage: number;
}

export interface FrameworkDetection {
  name: string;
  category: string;
  evidence_files: string[];
  confidence: string;
}

export interface DependencyRecord {
  ecosystem: string;
  name: string;
  version_spec: string;
  source_file: string;
  is_dev: boolean;
}

export interface EntryPoint {
  path: string;
  kind: string;
  description: string;
}

export interface MissingDocItem {
  name: string;
  expected_path: string;
  importance: string;
  rationale: string;
}

export interface SuspiciousFile {
  path: string;
  reason: string;
  size_bytes: number;
}

export interface DuplicateBlock {
  fingerprint: string;
  line_count: number;
  occurrences: { file_path: string; start_line: number; end_line: number }[];
  snippet: string;
}

export interface FileRecord {
  path: string;
  language: string;
  lines: number;
  size_bytes: number;
  sha256: string;
  is_test: boolean;
  is_config: boolean;
  is_binary: boolean;
}

export interface RepositoryInventory {
  repo_path: string;
  repo_name: string;
  project_fingerprint: string;
  total_files: number;
  total_source_files: number;
  total_lines: number;
  total_bytes: number;
  languages: LanguageStat[];
  frameworks: FrameworkDetection[];
  dependencies: DependencyRecord[];
  config_files: string[];
  entry_points: EntryPoint[];
  missing_documentation: MissingDocItem[];
  suspicious_or_unused_files: SuspiciousFile[];
  duplicated_blocks: DuplicateBlock[];
  directory_tree: string[];
  files: FileRecord[];
}

export interface DiagnosticFinding {
  finding_id: string;
  rule_id: string;
  category: string;
  severity: Severity;
  evidence_status: string;
  file_path: string;
  line_number: number | null;
  end_line: number | null;
  title: string;
  explanation: string;
  evidence: string;
  reproduction: string;
  suggested_fix: string;
  verification_method: string;
}

export interface SecurityFinding {
  finding_id: string;
  rule_id: string;
  category: string;
  severity: Severity;
  classification: string;
  cwe: string | null;
  owasp: string | null;
  file_path: string;
  line_number: number | null;
  title: string;
  explanation: string;
  evidence: string;
  reproduction: string;
  suggested_fix: string;
  verification_method: string;
}

export interface TestCaseResult {
  node_id: string;
  name: string;
  file_path: string;
  status: string;
  duration_ms: number;
  failure_category: string | null;
  message: string;
  traceback: string;
}

export interface MissingTestRecommendation {
  source_file: string;
  reason: string;
  suggested_test_file: string;
  untested_symbols: string[];
}

export interface TestLabResult {
  discovered_frameworks: string[];
  discovered_test_files: string[];
  discovered_test_count: number;
  execution_permitted: boolean;
  executed: boolean;
  execution_warning: string;
  framework_used: string | null;
  command: string[];
  return_code: number | null;
  timed_out: boolean;
  timeout_seconds: number;
  duration_ms: number;
  total_run: number;
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
  test_cases: TestCaseResult[];
  failure_categories: Record<string, number>;
  missing_test_recommendations: MissingTestRecommendation[];
  stdout: string;
  stderr: string;
  executed_at: string | null;
  rerun_of_run_id: string | null;
  selected_node_ids: string[];
}

export interface OperationRecord {
  operation_name: string;
  started_at: string;
  completed_at: string;
  duration_ms: number;
  files_examined: number;
  findings_produced: number;
  tests_executed: number;
  results_generated: number;
  manual_baseline_minutes: number;
  estimated_saved_minutes: number;
  baseline_formula: string;
}

export interface TimeSavingsReport {
  operations: OperationRecord[];
  total_actual_ms: number;
  total_actual_minutes: number;
  total_manual_baseline_minutes: number;
  estimated_time_saved_minutes: number;
  baseline_config: ManualBaselineConfig;
  methodology_note: string;
}

export interface GeneratedReport {
  filename: string;
  title: string;
  content: string;
  sha256: string;
  size_bytes: number;
  generated_at: string;
}

export interface ToolEnvironment {
  forge_version: string;
  python_version: string;
  platform: string;
  os_release: string;
  hostname: string;
  working_directory: string;
  tool_versions: Record<string, string>;
}

export interface ExecutionLogEntry {
  timestamp: string;
  level: string;
  stage: string;
  message: string;
}

export interface HealthScoreComponent {
  category: string;
  deduction: number;
  reason: string;
}

export interface HealthScoreBreakdown {
  score: number;
  grade: string;
  components: HealthScoreComponent[];
  methodology: string;
}

export interface RunRecord {
  run_id: string;
  created_at: string;
  completed_at: string;
  status: string;
  repo_path: string;
  repo_name: string;
  project_fingerprint: string;
  reproduced_from_run_id: string | null;
  config_snapshot: AnalysisConfig;
  environment: ToolEnvironment;
  inventory: RepositoryInventory;
  diagnostics: DiagnosticFinding[];
  security_findings: SecurityFinding[];
  security_disclaimer: string;
  test_result: TestLabResult;
  time_savings: TimeSavingsReport;
  health_score?: HealthScoreBreakdown;
  reports: Record<string, GeneratedReport>;
  report_checksums: Record<string, string>;
  execution_log: ExecutionLogEntry[];
}

export interface RunSummary {
  run_id: string;
  created_at: string;
  completed_at: string;
  status: string;
  repo_path: string;
  repo_name: string;
  project_fingerprint: string;
  reproduced_from_run_id: string | null;
  total_files: number;
  diagnostic_count: number;
  security_count: number;
  tests_executed: boolean;
  tests_passed: number;
  tests_failed: number;
  tests_errors: number;
  actual_duration_ms: number;
  estimated_saved_minutes: number;
  health_score?: number;
  health_grade?: string;
}

export interface PresetRepo {
  name: string;
  path: string;
  description: string;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  db_path: string;
  stats: {
    total_runs: number;
    distinct_repos: number;
    total_diagnostics: number;
    total_security_findings: number;
    total_actual_ms: number;
    total_saved_minutes: number;
  };
  presets: PresetRepo[];
  timestamp: string;
}

export interface BrowseResponse {
  current_path: string;
  parent_path: string | null;
  directories: {
    name: string;
    path: string;
    is_dir: boolean;
    is_repo_hint: boolean;
  }[];
}

export interface FindingDeltaSummary {
  finding_id: string;
  rule_id: string;
  category: string;
  severity: string;
  file_path: string;
  line_number: number | null;
  title: string;
}

export interface RunComparison {
  base_run_id: string;
  target_run_id: string;
  base_repo_path: string;
  target_repo_path: string;
  same_repository: boolean;
  same_fingerprint: boolean;
  base_fingerprint: string;
  target_fingerprint: string;
  exact_reproduction_possible: boolean;
  environmental_differences: {
    field: string;
    base_value: string;
    target_value: string;
    impact: string;
  }[];
  diagnostic_delta: {
    resolved: FindingDeltaSummary[];
    persisting: FindingDeltaSummary[];
    newly_introduced: FindingDeltaSummary[];
  };
  security_delta: {
    resolved: FindingDeltaSummary[];
    persisting: FindingDeltaSummary[];
    newly_introduced: FindingDeltaSummary[];
  };
  test_delta: {
    base_executed: boolean;
    target_executed: boolean;
    newly_passing: string[];
    newly_failing: string[];
    still_failing: string[];
    still_passing: string[];
    added_tests: string[];
    removed_tests: string[];
    summary_base: Record<string, number>;
    summary_target: Record<string, number>;
  };
  metrics_delta: Record<string, number>;
}
