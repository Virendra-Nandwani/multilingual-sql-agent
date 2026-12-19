"""Pydantic response schemas for health, schema, query, and dashboard endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    app_name: str
    version: str
    environment: str
    database_connected: bool
    database_exists: bool
    database_name: str
    active_dataset_type: str = Field(examples=["sample", "uploaded"])
    table_count: int
    llm_configured: bool
    error: str | None = None


class ColumnInfo(BaseModel):
    name: str
    type: str
    nullable: bool
    default_value: Any = None
    primary_key: bool


class ForeignKeyInfo(BaseModel):
    column: str
    referenced_table: str
    referenced_column: str


class TableSchemaInfo(BaseModel):
    name: str
    row_count: int
    columns: List[ColumnInfo]
    foreign_keys: List[ForeignKeyInfo] = Field(default_factory=list)
    categorical_values: Dict[str, List[Any]] = Field(default_factory=dict)
    sample_rows: List[Dict[str, Any]] = Field(default_factory=list)


class DateRangeInfo(BaseModel):
    table: str
    column: str
    min_date: str | None = None
    max_date: str | None = None


class SchemaResponse(BaseModel):
    database_name: str
    active_dataset_type: str
    table_count: int
    is_retail_schema: bool
    tables: List[TableSchemaInfo]
    date_ranges: List[DateRangeInfo] = Field(default_factory=list)
    glossary: Dict[str, str] = Field(default_factory=dict)
    schema_text: str


class AttemptTraceResponse(BaseModel):
    attempt: int
    sql: str
    intent_mapping: str = ""
    success: bool
    row_count: int = 0
    error: str | None = None
    latency_ms: float = 0.0


class ChartRecommendation(BaseModel):
    recommended_type: str
    available_types: List[str] = Field(default_factory=list)
    x_axis: str | None = None
    y_axis: str | None = None
    color_axis: str | None = None
    numeric_columns: List[str] = Field(default_factory=list)
    categorical_columns: List[str] = Field(default_factory=list)
    is_single_metric: bool = False


class QueryResponse(BaseModel):
    question: str
    requested_language: str
    detected_language: str
    status: str = Field(examples=["success", "error"])
    success: bool
    sql: str
    columns: List[str] = Field(default_factory=list)
    results: List[Dict[str, Any]] = Field(default_factory=list)
    rows: List[List[Any]] = Field(default_factory=list)
    row_count: int = 0
    answer: str = ""
    self_corrected: bool = False
    attempts_count: int = 0
    succeeded_on_attempt: int | None = None
    latency_ms: float = 0.0
    total_tokens: int = 0
    attempts: List[AttemptTraceResponse] = Field(default_factory=list)
    error: str | None = None
    chart_type: str = "table"
    chart_recommendation: ChartRecommendation


class DashboardSummaryResponse(BaseModel):
    dataset_type: str
    database_name: str
    active_dataset_type: str
    is_retail_schema: bool
    is_multi_period: bool
    tables: List[str] = Field(default_factory=list)
    table_row_counts: Dict[str, int] = Field(default_factory=dict)
    date_range: Dict[str, str | None] | None = None
    kpis: Dict[str, Any] = Field(default_factory=dict)
    breakdowns: Dict[str, Any] = Field(default_factory=dict)
