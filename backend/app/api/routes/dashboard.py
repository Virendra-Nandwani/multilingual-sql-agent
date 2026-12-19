"""Dashboard KPI summary endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.dependencies import get_db_manager
from backend.app.database.connection import ActiveDatabaseManager
from backend.app.schemas.response import DashboardSummaryResponse
from backend.app.services.dashboard_service import build_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse, summary="Get dashboard KPIs and dataset summary")
def get_dashboard_summary(
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
) -> DashboardSummaryResponse:
    active_db = db_manager.get_active_db_path()
    summary = build_dashboard_summary(active_db)
    return DashboardSummaryResponse(
        active_dataset_type="uploaded" if db_manager.is_uploaded() else "sample",
        **summary,
    )
