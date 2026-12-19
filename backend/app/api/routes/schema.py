"""Database schema inspection endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.app.api.dependencies import get_db_manager
from backend.app.database.connection import ActiveDatabaseManager
from backend.app.schemas.response import SchemaResponse
from backend.app.services.schema_service import get_structured_schema

router = APIRouter(tags=["Schema"])


@router.get("/schema", response_model=SchemaResponse, summary="Inspect active database schema")
def get_schema(
    sample_rows: int = Query(default=3, ge=0, le=10, description="Sample rows to include per table."),
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
) -> SchemaResponse:
    active_db = db_manager.get_active_db_path()
    schema_meta = get_structured_schema(active_db, sample_rows=sample_rows)
    return SchemaResponse(
        active_dataset_type="uploaded" if db_manager.is_uploaded() else "sample",
        **schema_meta,
    )
