"""SQLite read-only connection helpers and active dataset manager."""

from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator

from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import DatasetNotFoundError


def build_readonly_sqlite_uri(db_path: str | Path) -> str:
    """Build a properly escaped SQLite read-only file URI (safe on Windows and paths with spaces)."""
    resolved = Path(db_path).resolve()
    return f"{resolved.as_uri()}?mode=ro"


@contextmanager
def get_readonly_connection(
    db_path: str | Path,
    timeout_sec: float = 5.0,
) -> Iterator[sqlite3.Connection]:
    """Open a read-only SQLite connection with query_only pragma and progress-handler timeout."""
    resolved = Path(db_path).resolve()
    if not resolved.exists() or not resolved.is_file():
        raise DatasetNotFoundError(f"Database file not found: {resolved.name}")

    uri = build_readonly_sqlite_uri(resolved)
    conn = sqlite3.connect(uri, uri=True, timeout=timeout_sec)
    deadline = time.monotonic() + max(0.5, timeout_sec)

    def _timeout_guard() -> int:
        return 1 if time.monotonic() > deadline else 0

    try:
        conn.execute("PRAGMA query_only = ON;")
        conn.set_progress_handler(_timeout_guard, 1000)
        yield conn
    finally:
        conn.set_progress_handler(None, 0)
        conn.close()


def check_database_health(db_path: str | Path, timeout_sec: float = 3.0) -> Dict[str, Any]:
    """Check SQLite read-only connectivity and return safe metadata."""
    resolved = Path(db_path).resolve()
    if not resolved.exists() or not resolved.is_file():
        return {
            "connected": False,
            "database_exists": False,
            "table_count": 0,
            "database_name": resolved.name,
            "error": "Database file does not exist.",
        }

    try:
        with get_readonly_connection(resolved, timeout_sec=timeout_sec) as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchone()
            table_count = int(row[0]) if row else 0
            conn.execute("SELECT 1;").fetchone()
        return {
            "connected": True,
            "database_exists": True,
            "table_count": table_count,
            "database_name": resolved.name,
            "error": None,
        }
    except sqlite3.Error:
        return {
            "connected": False,
            "database_exists": True,
            "table_count": 0,
            "database_name": resolved.name,
            "error": "Failed to connect to SQLite database.",
        }


class ActiveDatabaseManager:
    """Thread-safe tracker for the active database (default sample DB or isolated uploaded DB)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._lock = threading.RLock()
        self._default_db_path: Path = self._settings.resolved_database_path
        self._active_db_path: Path = self._default_db_path
        self._is_uploaded: bool = False
        self._upload_meta: Dict[str, Any] | None = None

    @property
    def default_db_path(self) -> Path:
        return self._default_db_path

    def get_active_db_path(self) -> Path:
        with self._lock:
            if self._is_uploaded and not self._active_db_path.exists():
                self._active_db_path = self._default_db_path
                self._is_uploaded = False
                self._upload_meta = None
            return self._active_db_path

    def is_uploaded(self) -> bool:
        with self._lock:
            return self._is_uploaded and self._active_db_path.exists()

    def get_upload_metadata(self) -> Dict[str, Any] | None:
        with self._lock:
            return dict(self._upload_meta) if self._upload_meta else None

    def set_uploaded_database(self, db_path: Path, metadata: Dict[str, Any]) -> None:
        resolved = db_path.resolve()
        if resolved == self._default_db_path.resolve():
            raise ValueError("Uploaded database path must not match the default database.")
        with self._lock:
            self._active_db_path = resolved
            self._is_uploaded = True
            self._upload_meta = dict(metadata)

    def reset_to_default(self) -> Path:
        with self._lock:
            self._active_db_path = self._default_db_path
            self._is_uploaded = False
            self._upload_meta = None
            return self._default_db_path
