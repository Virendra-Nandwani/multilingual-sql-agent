"""Centralized Pydantic settings loaded via python-dotenv and environment variables."""

from __future__ import annotations

import tempfile
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "retail_india.db"
DEFAULT_UPLOAD_DIR = Path(tempfile.gettempdir()) / "multilingual_sql_agent_uploads"

# Load backend/.env first if present, falling back to repo root .env without overriding real env vars
load_dotenv(BACKEND_ROOT / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)


class Settings(BaseSettings):
    """Application runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "RetailPulse BI — Multilingual SQL API"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = False

    # Groq API configuration (never exposed via API responses)
    groq_api_key: str = Field(default="", repr=False)
    groq_model: str = ""
    groq_timeout_sec: float = Field(default=45.0, ge=1.0, le=180.0)

    # Database & isolated upload storage
    database_path: str = str(DEFAULT_DB_PATH)
    upload_dir: str = str(DEFAULT_UPLOAD_DIR)

    # Security & query guardrails
    sql_default_limit: int = Field(default=200, ge=1, le=500)
    sql_max_limit: int = Field(default=500, ge=1, le=1000)
    sql_timeout_sec: float = Field(default=5.0, ge=0.5, le=30.0)
    agent_max_retries: int = Field(default=3, ge=0, le=5)

    # Upload validation limits
    max_upload_files: int = Field(default=12, ge=1, le=24)
    max_upload_file_size_mb: int = Field(default=20, ge=1, le=100)

    # CORS origins for React + TypeScript development
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> List[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return []

    @property
    def resolved_database_path(self) -> Path:
        raw = Path(self.database_path)
        if raw.is_absolute():
            return raw.resolve()
        # Try relative to backend root first, then project root
        backend_candidate = (BACKEND_ROOT / raw).resolve()
        if backend_candidate.exists():
            return backend_candidate
        return (PROJECT_ROOT / raw).resolve()

    @property
    def resolved_upload_dir(self) -> Path:
        return Path(self.upload_dir).resolve()

    @property
    def max_upload_file_size_bytes(self) -> int:
        return self.max_upload_file_size_mb * 1024 * 1024

    @property
    def is_groq_configured(self) -> bool:
        return bool((self.groq_api_key or "").strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
