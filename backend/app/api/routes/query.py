"""Multilingual natural-language to SQL query endpoint."""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends

from backend.app.agents.sql_agent import MultilingualSQLAgent
from backend.app.api.dependencies import (
    get_app_settings,
    get_db_manager,
    get_llm_backend_factory,
)
from backend.app.core.config import Settings
from backend.app.core.exceptions import LLMServiceError
from backend.app.database.connection import ActiveDatabaseManager
from backend.app.schemas.query import QueryRequest
from backend.app.schemas.response import (
    AttemptTraceResponse,
    ChartRecommendation,
    QueryResponse,
)
from backend.app.services.chart_service import build_chart_recommendation
from backend.app.services.llm_client import LLMBackend

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Query"])


@router.post("/query", response_model=QueryResponse, summary="Run a multilingual Text-to-SQL query")
def run_query(
    payload: QueryRequest,
    settings: Settings = Depends(get_app_settings),
    db_manager: ActiveDatabaseManager = Depends(get_db_manager),
    llm_factory: Callable[[], LLMBackend] = Depends(get_llm_backend_factory),
) -> QueryResponse:
    llm = llm_factory()
    active_db = db_manager.get_active_db_path()
    max_retries = payload.max_retries if payload.max_retries is not None else settings.agent_max_retries

    agent = MultilingualSQLAgent(
        db_path=active_db,
        llm=llm,
        max_retries=max_retries,
        default_limit=settings.sql_default_limit,
        timeout_sec=settings.sql_timeout_sec,
        max_limit=settings.sql_max_limit,
    )

    try:
        res = agent.run(
            question=payload.question,
            summarize=payload.summarize,
            language=payload.language,
        )
    except RuntimeError as exc:
        logger.warning("LLM backend failure during query execution: %s", type(exc).__name__)
        raise LLMServiceError("The language model service failed to process the request.") from exc

    rows_as_lists = [list(row) for row in res.rows]
    results_as_dicts = [dict(zip(res.columns, row)) for row in res.rows]
    chart_meta = build_chart_recommendation(res.columns, res.rows, res.chart_type)

    traces = [
        AttemptTraceResponse(
            attempt=trace.attempt,
            sql=trace.sql,
            intent_mapping=trace.intent_mapping,
            success=trace.success,
            row_count=trace.row_count,
            error=trace.error,
            latency_ms=trace.latency_ms,
        )
        for trace in res.attempts
    ]

    return QueryResponse(
        question=res.question,
        requested_language=payload.language,
        detected_language=res.detected_language,
        status="success" if res.success else "error",
        success=res.success,
        sql=res.final_sql,
        columns=res.columns,
        results=results_as_dicts,
        rows=rows_as_lists,
        row_count=len(res.rows),
        answer=res.answer,
        self_corrected=res.self_corrected,
        attempts_count=len(res.attempts),
        succeeded_on_attempt=res.succeeded_on_attempt,
        latency_ms=res.total_latency_ms,
        total_tokens=res.total_tokens,
        attempts=traces,
        error=res.error,
        chart_type=res.chart_type,
        chart_recommendation=ChartRecommendation(**chart_meta),
    )
