"""Pydantic response schemas for CSV/Excel upload endpoints."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class UploadedTableInfo(BaseModel):
    table_name: str
    source_label: str
    report_period: str
    period_order: int
    row_count: int
    columns: List[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    status: str = "success"
    message: str
    file_count: int
    table_count: int
    truncated_files: int = 0
    has_combined: bool = False
    combined_table_name: str | None = None
    combined_rows: int = 0
    tables: List[UploadedTableInfo] = Field(default_factory=list)


class DatasetResetResponse(BaseModel):
    status: str = "success"
    active_dataset_type: str = "sample"
    database_name: str
    message: str
