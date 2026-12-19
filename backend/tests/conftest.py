"""Shared pytest fixtures for offline backend tests."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.dependencies import get_llm_backend_factory
from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.app.services.llm_client import LLMResponse
from data.seed_db import seed_database


class MockLLMBackend:
    """Deterministic offline LLM backend returning queued responses."""

    def __init__(self, responses: List[str]) -> None:
        self._responses = list(responses)
        self.calls: List[List[Dict[str, str]]] = []

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        self.calls.append(messages)
        if not self._responses:
            raise AssertionError("MockLLMBackend ran out of queued responses.")
        return LLMResponse(
            content=self._responses.pop(0),
            latency_ms=11.2,
            prompt_tokens=60,
            completion_tokens=40,
            total_tokens=100,
        )


@pytest.fixture
def temp_db_path(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_retail_india.db"
    seed_database(db_file, seed=42)
    return db_file


@pytest.fixture
def temp_upload_dir(tmp_path: Path) -> Path:
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


@pytest.fixture
def test_settings(temp_db_path: Path, temp_upload_dir: Path) -> Settings:
    return Settings(
        groq_api_key="",
        groq_model="",
        database_path=str(temp_db_path),
        upload_dir=str(temp_upload_dir),
        max_upload_file_size_mb=1,
    )


@pytest.fixture
def app(test_settings: Settings):
    return create_app(settings=test_settings)


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def override_llm(app):
    def _set(responses: List[str]) -> MockLLMBackend:
        mock = MockLLMBackend(responses)
        app.dependency_overrides[get_llm_backend_factory] = lambda: (lambda: mock)
        return mock

    yield _set
    app.dependency_overrides.pop(get_llm_backend_factory, None)
