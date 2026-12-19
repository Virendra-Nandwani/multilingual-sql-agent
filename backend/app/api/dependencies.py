"""Shared FastAPI dependency providers."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, Request

from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import ConfigurationError
from backend.app.database.connection import ActiveDatabaseManager
from backend.app.services.llm_client import GroqClient, LLMBackend


def get_app_settings(request: Request) -> Settings:
    """Return Settings attached to app.state or fallback to cached settings."""
    return getattr(request.app.state, "settings", None) or get_settings()


def get_db_manager(request: Request) -> ActiveDatabaseManager:
    """Return the active database manager stored on app.state."""
    return request.app.state.db_manager


def get_llm_backend(settings: Settings = Depends(get_app_settings)) -> LLMBackend:
    """Instantiate GroqClient from backend configuration without exposing secrets."""
    api_key = (settings.groq_api_key or "").strip()
    if not api_key:
        raise ConfigurationError(
            "Server configuration error: GROQ_API_KEY is not configured."
        )
    return GroqClient(
        api_key=api_key,
        model=settings.groq_model.strip() or None,
        timeout_sec=settings.groq_timeout_sec,
    )


def get_llm_backend_factory(
    settings: Settings = Depends(get_app_settings),
) -> Callable[[], LLMBackend]:
    """Return a lazy LLMBackend factory so Pydantic request validation always runs first."""
    return lambda: get_llm_backend(settings)
