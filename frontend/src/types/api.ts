export type LanguageOption = 'auto' | 'English' | 'Hinglish' | 'Hindi';

export type ChartTypeOption =
  | 'bar'
  | 'horizontal_bar'
  | 'line'
  | 'area'
  | 'pie'
  | 'table';

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_connected: boolean;
  database_exists: boolean;
  database_name: string;
  active_dataset_type: 'sample' | 'uploaded' | string;
  table_count: number;
  llm_configured: boolean;
  error: string | null;
}

export interface ColumnInfo {
  name: string;
  type: string;
  nullable: boolean;
  default_value: unknown;
  primary_key: boolean;
}

export interface ForeignKeyInfo {
  column: string;
  referenced_table: string;
  referenced_column: string;
}

export interface TableSchemaInfo {
  name: string;
  row_count: number;
  columns: ColumnInfo[];
  foreign_keys: ForeignKeyInfo[];
  categorical_values: Record<string, unknown[]>;
  sample_rows: Record<string, unknown>[];
}

export interface DateRangeInfo {
  table: string;
  column: string;
  min_date: string | null;
  max_date: string | null;
}

export interface SchemaResponse {
  database_name: string;
  active_dataset_type: string;
  table_count: number;
  is_retail_schema: boolean;
  tables: TableSchemaInfo[];
  date_ranges: DateRangeInfo[];
  glossary: Record<string, string>;
  schema_text: string;
}

export interface QueryRequest {
  question: string;
  language: LanguageOption;
  summarize: boolean;
  max_retries?: number | null;
}

export interface AttemptTrace {
  attempt: number;
  sql: string;
  intent_mapping: string;
  success: boolean;
  row_count: number;
  error: string | null;
  latency_ms: number;
}

export interface ChartRecommendation {
  recommended_type: string;
  available_types: string[];
  x_axis: string | null;
  y_axis: string | null;
  color_axis: string | null;
  numeric_columns: string[];
  categorical_columns: string[];
  is_single_metric: boolean;
}

export interface QueryResponse {
  question: string;
  requested_language: string;
  detected_language: string;
  status: 'success' | 'error' | string;
  success: boolean;
  sql: string;
  columns: string[];
  results: Record<string, unknown>[];
  rows: unknown[][];
  row_count: number;
  answer: string;
  self_corrected: boolean;
  attempts_count: number;
  succeeded_on_attempt: number | null;
  latency_ms: number;
  total_tokens: number;
  attempts: AttemptTrace[];
  error: string | null;
  chart_type: string;
  chart_recommendation: ChartRecommendation;
}

export interface RetailMonthlyPoint {
  month: string;
  month_label: string;
  revenue: number;
  profit: number;
  orders: number;
}

export interface RetailCategoryPoint {
  category: string;
  revenue: number;
  profit: number;
  units: number;
}

export interface RetailCityPoint {
  city: string;
  state: string;
  revenue: number;
  profit: number;
  orders: number;
  customers: number;
}

export interface RetailPaymentPoint {
  payment_method: string;
  revenue: number;
  orders: number;
}

export interface RetailStatusPoint {
  status: string;
  orders: number;
  revenue: number;
}

export interface PeriodSummaryPoint {
  report_period: string;
  records: number;
  primary_total: number | null;
  primary_avg: number | null;
  share_pct: number | null;
  mom_growth_pct: number | null;
  cum_primary: number | null;
}

export interface DashboardSummaryResponse {
  dataset_type: 'retail_india' | 'uploaded_multi_period' | 'uploaded_generic' | string;
  database_name: string;
  active_dataset_type: string;
  is_retail_schema: boolean;
  is_multi_period: boolean;
  tables: string[];
  table_row_counts: Record<string, number>;
  date_range: { min_date: string | null; max_date: string | null } | null;
  kpis: Record<string, unknown>;
  breakdowns: {
    monthly_trend?: RetailMonthlyPoint[];
    by_category?: RetailCategoryPoint[] | Record<string, unknown>[];
    by_city?: RetailCityPoint[];
    by_payment_method?: RetailPaymentPoint[];
    by_status?: RetailStatusPoint[];
    period_summary?: PeriodSummaryPoint[];
    [key: string]: unknown;
  };
}

export interface UploadedTableInfo {
  table_name: string;
  source_label: string;
  report_period: string;
  period_order: number;
  row_count: number;
  columns: string[];
}

export interface UploadResponse {
  status: string;
  message: string;
  file_count: number;
  table_count: number;
  truncated_files: number;
  has_combined: boolean;
  combined_table_name: string | null;
  combined_rows: number;
  tables: UploadedTableInfo[];
}

export interface DatasetResetResponse {
  status: string;
  active_dataset_type: string;
  database_name: string;
  message: string;
}

export interface ValidationErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorInfo {
  statusCode: number | null;
  errorCode: string;
  message: string;
  fieldErrors?: ValidationErrorDetail[];
  isNetworkError: boolean;
}

export interface SessionQueryRecord {
  id: string;
  timestamp: string;
  response: QueryResponse;
}

export interface UserPreferences {
  defaultLanguage: LanguageOption;
  defaultSummarize: boolean;
  defaultMaxRetries: number;
  defaultChartType: ChartTypeOption;
}
