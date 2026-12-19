"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.dependencies import get_app_settings, get_db_manager
from backend.app.core.config import Settings
from backend.app.database.connection import ActiveDatabaseManager, check_database_health
from backend.app.schemas.response import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Check backend and database health")
def get_health(
    settings: Settings = Depends(get_app_settings),
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
) -> HealthResponse:
    active_db = db_manager.get_active_db_path()
    db_health = check_database_health(active_db, timeout_sec=settings.sql_timeout_sec)
    is_ok = bool(db_health["connected"])
    return HealthResponse(
        status="ok" if is_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database_connected=bool(db_health["connected"]),
        database_exists=bool(db_health["database_exists"]),
        database_name=str(db_health["database_name"]),
        active_dataset_type="uploaded" if db_manager.is_uploaded() else "sample",
        table_count=int(db_health["table_count"]),
        llm_configured=settings.is_groq_configured,
        error=db_health["error"],
    )
