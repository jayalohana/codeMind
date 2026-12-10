/** Types mirroring the FastAPI schemas in apps/api/app/models/analysis.py. */

export interface RepositoryMetadata {
  owner: string;
  name: string;
  url: string;
  commit_sha: string | null;
}

export interface EntryPointRef {
  path: string;
  reason: string;
  confidence: "confirmed" | "likely";
  source: "manifest" | "convention" | "inferred";
}

export interface FileAnalysis {
  id: string;
  path: string;
  language: string;
  size_bytes: number;
  lines_total: number;
  lines_blank: number;
  lines_comment: number;
  function_count: number;
  class_count: number;
  import_count: number;
  export_count: number;
  has_parse_error: boolean;
}

export interface SymbolRef {
  id: string;
  file_path: string;
  name: string;
  kind: "function" | "arrow_function" | "function_expression" | "class" | "method";
  start_line: number;
  end_line: number;
  exported: boolean;
  parent: string | null;
}

export interface ImportRef {
  file_path: string;
  source: string;
  kind: "import" | "require" | "dynamic_import";
  start_line: number;
  end_line: number;
  /** Analysed file this relative import resolves to; null for packages/unresolved. */
  resolved_path: string | null;
}

export interface ExportRef {
  file_path: string;
  name: string;
  kind: "declaration" | "named" | "default" | "commonjs";
  start_line: number;
  end_line: number;
}

export interface RepositoryStatistics {
  total_files: number;
  javascript_files: number;
  typescript_files: number;
  lines_total: number;
  lines_blank: number;
  lines_comment: number;
  lines_of_code: number;
  function_count: number;
  method_count: number;
  class_count: number;
  import_count: number;
  export_count: number;
  skipped_files: number;
  largest_files: FileAnalysis[];
}

export interface CitationRef {
  file_path: string;
  start_line: number;
  end_line: number;
  label: string;
  snippet: string;
  url: string | null;
}

export interface AskResponse {
  question: string;
  answer: string;
  citations: CitationRef[];
  matches: CitationRef[];
  unverified_parts: string[];
  evidence_strength: "strong" | "weak";
  provider_status: "ok" | "not_configured" | "unavailable";
  repository: RepositoryMetadata;
}

export interface AnalysisResponse {
  repository: RepositoryMetadata;
  entry_points: EntryPointRef[];
  statistics: RepositoryStatistics;
  files: FileAnalysis[];
  symbols: SymbolRef[];
  imports: ImportRef[];
  exports: ExportRef[];
  warnings: string[];
}
