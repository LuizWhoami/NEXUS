export type SourceType = "CSV" | "XLSX" | "MANUAL" | "API";
export type TargetDomain = "TRANSACTIONS" | "SALES" | "CUSTOMERS";

export type ImportStatus =
  | "UPLOADED"
  | "PREVIEWED"
  | "MAPPED"
  | "VALIDATED"
  | "NEEDS_REVIEW"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED";

export interface FieldSpec {
  key: string;
  label: string;
  field_type: "string" | "date" | "decimal" | "enum" | "email";
  required: boolean;
  description: string;
  allowed_values: string[];
  aliases: string[];
}

export type DomainSchemasResponse = Record<TargetDomain, FieldSpec[]>;

export interface ImportMapping {
  id: string;
  name: string;
  target_domain: TargetDomain;
  column_map: Record<string, string>;
  transforms: Record<string, unknown>;
  is_default: boolean;
  updated_at: string;
}

export interface DataSource {
  id: string;
  name: string;
  source_type: SourceType;
  target_domain: TargetDomain;
  description: string;
  config: Record<string, unknown>;
  is_active: boolean;
  imports_count: number;
  mappings: ImportMapping[];
  created_at: string;
  updated_at: string;
}

export interface ColumnStat {
  inferred_type: "numeric" | "date" | "text" | "empty";
  non_empty_count: number;
  missing_count: number;
  completeness_pct: number;
  sample_values: string[];
}

export interface DataQualityReport {
  id: string;
  overall_score: string;
  completeness_score: string;
  validity_score: string;
  uniqueness_score: string;
  consistency_score: string;
  methodology_version: string;
  weights: Record<string, number>;
  missing_fields_breakdown: Record<string, number>;
  validation_issues_breakdown: Record<string, number>;
  recommendations: string[];
  created_at: string;
}

export interface ValidationErrorDetail {
  field: string;
  code: string;
  message: string;
}

export interface ImportErrorSummaryItem {
  row_number: number;
  errors: ValidationErrorDetail[];
  duplicate_reason: string;
}

export interface ImportJob {
  id: string;
  data_source: string;
  data_source_name: string;
  uploaded_by_email: string | null;
  target_domain: TargetDomain;
  original_filename: string;
  file_format: string;
  file_hash: string;
  file_size_bytes: number;
  status: ImportStatus;
  detected_columns: string[];
  column_stats: Record<string, ColumnStat>;
  preview_rows: Record<string, string>[];
  applied_mapping: Record<string, string>;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  imported_rows: number;
  error_summary: ImportErrorSummaryItem[];
  quality_report: DataQualityReport | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface UploadImportResponse {
  import_job: ImportJob;
  suggested_mapping: Record<string, string>;
}

export interface RawRecordItem {
  id: string;
  row_number: number;
  external_id: string;
  raw_payload: Record<string, string>;
  normalized_payload: Record<string, unknown>;
  validation_errors: ValidationErrorDetail[];
  is_valid: boolean;
  is_duplicate: boolean;
  duplicate_reason: string;
  is_committed: boolean;
}
