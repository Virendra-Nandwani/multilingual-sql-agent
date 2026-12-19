"""CSV and Excel dataset upload endpoints."""

from __future__ import annotations

from typing import List, Tuple

from fastapi import APIRouter, Depends, File, Form, UploadFile

from backend.app.api.dependencies import get_app_settings, get_db_manager
from backend.app.core.config import Settings
from backend.app.core.exceptions import UploadValidationError
from backend.app.database.connection import ActiveDatabaseManager
from backend.app.schemas.upload import (
    DatasetResetResponse,
    UploadedTableInfo,
    UploadResponse,
)
from backend.app.services.upload_service import (
    ingest_upload_payloads,
    validate_upload_metadata,
)

router = APIRouter(tags=["Upload"])


async def _read_bounded_upload(upload: UploadFile, max_bytes: int) -> Tuple[str, bytes]:
    """Read an uploaded file safely without exceeding memory cap."""
    filename = upload.filename or ""
    # Early extension/name check before buffering bytes
    chunks: List[bytes] = []
    total_read = 0
    chunk_size = 1024 * 1024  # 1 MiB

    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            max_mb = max_bytes / (1024 * 1024)
            raise UploadValidationError(
                f"File '{filename}' exceeds maximum allowed size of {max_mb:.1f} MB."
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    safe_name = validate_upload_metadata(filename, len(content), max_bytes)
    return safe_name, content


@router.post("/upload", response_model=UploadResponse, summary="Upload CSV or Excel datasets")
async def upload_datasets(
    files: List[UploadFile] = File(..., description="One or more .csv, .xlsx, or .xlsm files."),
    combine_compatible: bool = Form(
        default=True,
        description="Consolidate compatible tables into combined_reports for multi-period analysis.",
    ),
    settings: Settings = Depends(get_app_settings),
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
) -> UploadResponse:
    if not files:
        raise UploadValidationError("Please upload at least one CSV or Excel file.")

    payloads: List[Tuple[str, bytes]] = []
    for uf in files:
        try:
            payload = await _read_bounded_upload(uf, settings.max_upload_file_size_bytes)
            payloads.append(payload)
        finally:
            await uf.close()

    summary = ingest_upload_payloads(
        files=payloads,
        upload_dir=settings.resolved_upload_dir,
        combine_compatible=combine_compatible,
        max_files=settings.max_upload_files,
        max_file_size_bytes=settings.max_upload_file_size_bytes,
        protected_paths=(db_manager.default_db_path,),
    )

    upload_meta = {
        "file_count": summary.file_count,
        "table_count": len(summary.tables),
        "has_combined": summary.has_combined,
        "combined_table_name": summary.combined_table_name,
        "combined_rows": summary.combined_rows,
        "truncated_files": summary.truncated_files,
    }
    db_manager.set_uploaded_database(summary.db_path, upload_meta)

    tables_info = [
        UploadedTableInfo(
            table_name=tbl.table_name,
            source_label=tbl.source_label,
            report_period=tbl.report_period,
            period_order=tbl.period_order,
            row_count=len(tbl.df),
            columns=list(tbl.df.columns),
        )
        for tbl in summary.tables
    ]

    if summary.has_combined:
        message = (
            f"Loaded {summary.file_count} file(s) ({len(summary.tables)} table(s)) "
            f"and consolidated into '{summary.combined_table_name}' ({summary.combined_rows:,} rows)."
        )
    else:
        message = f"Loaded {summary.file_count} file(s) into {len(summary.tables)} SQLite table(s)."

    return UploadResponse(
        status="success",
        message=message,
        file_count=summary.file_count,
        table_count=len(summary.tables),
        truncated_files=summary.truncated_files,
        has_combined=summary.has_combined,
        combined_table_name=summary.combined_table_name,
        combined_rows=summary.combined_rows,
        tables=tables_info,
    )


@router.post("/upload/reset", response_model=DatasetResetResponse, summary="Switch back to default sample database")
def reset_dataset(
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
) -> DatasetResetResponse:
    default_db = db_manager.reset_to_default()
    return DatasetResetResponse(
        status="success",
        active_dataset_type="sample",
        database_name=default_db.name,
        message="Active database reset to the default sample database.",
    )
