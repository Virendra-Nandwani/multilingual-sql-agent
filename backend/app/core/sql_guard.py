"""Read-only SQL validation and safe SQLite execution."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Tuple

from backend.app.core.exceptions import DatasetNotFoundError
from backend.app.database.connection import get_readonly_connection

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "REPLACE",
    "TRUNCATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    "LOAD_EXTENSION",
}


@dataclass
class GuardResult:
    is_safe: bool
    normalized_sql: str
    error: str | None = None


@dataclass
class ExecutionResult:
    success: bool
    columns: List[str]
    rows: List[Tuple[Any, ...]]
    error: str | None = None
    normalized_sql: str = ""


def _strip_sql_comments_and_literals(sql: str) -> str:
    """Strip string literals and SQL comments before checking forbidden keywords."""
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    no_single = re.sub(r"'(?:''|[^'])*'", "''", no_line)
    return no_single


def clean_llm_sql(raw_sql: str) -> str:
    """Extract raw SQL from markdown fences if present."""
    text = (raw_sql or "").strip()
    fence_match = re.search(r"```(?:sql)?\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()
    if text.endswith(";"):
        text = text[:-1].strip()
    return text


def validate_readonly_sql(
    raw_sql: str,
    default_limit: int = 200,
    max_limit: int | None = None,
) -> GuardResult:
    """Ensure SQL is a single read-only SELECT or WITH statement."""
    sql = clean_llm_sql(raw_sql)
    if not sql:
        return GuardResult(False, "", "Empty SQL query generated.")

    stripped = _strip_sql_comments_and_literals(sql).strip()
    if ";" in stripped:
        return GuardResult(False, sql, "Multiple SQL statements are not allowed.")

    first_token_match = re.match(r"^\s*([A-Za-z]+)", stripped)
    if not first_token_match:
        return GuardResult(False, sql, "Could not parse SQL statement type.")

    first_keyword = first_token_match.group(1).upper()
    if first_keyword not in {"SELECT", "WITH"}:
        return GuardResult(
            False,
            sql,
            f"Only read-only SELECT/WITH queries are allowed (got {first_keyword}).",
        )

    tokens = set(re.findall(r"\b[A-Za-z_]+\b", stripped.upper()))
    blocked = sorted(tokens.intersection(FORBIDDEN_KEYWORDS))
    if blocked:
        return GuardResult(
            False,
            sql,
            f"Forbidden SQL keyword(s) detected: {', '.join(blocked)}.",
        )

    # Enforce row limit if not already specified at outer query level
    limit_match = re.search(r"\bLIMIT\s+(\d+)\s*$", stripped, flags=re.IGNORECASE)
    if limit_match:
        if max_limit is not None and int(limit_match.group(1)) > max_limit:
            sql = re.sub(
                r"\bLIMIT\s+(\d+)\s*$",
                f"LIMIT {max_limit}",
                sql,
                count=1,
                flags=re.IGNORECASE,
            )
    elif default_limit > 0:
        effective_limit = min(default_limit, max_limit) if max_limit is not None else default_limit
        sql = f"{sql}\nLIMIT {effective_limit}"

    return GuardResult(True, sql, None)


def execute_readonly_sql(
    db_path: str | Path,
    raw_sql: str,
    default_limit: int = 200,
    timeout_sec: float = 5.0,
    max_limit: int | None = None,
) -> ExecutionResult:
    """Validate and safely execute a read-only SQLite query with timeout and row caps."""
    guard = validate_readonly_sql(raw_sql, default_limit=default_limit, max_limit=max_limit)
    if not guard.is_safe:
        return ExecutionResult(
            success=False,
            columns=[],
            rows=[],
            error=guard.error,
            normalized_sql=guard.normalized_sql,
        )

    fetch_cap = max_limit if max_limit is not None else (default_limit if default_limit > 0 else None)
    try:
        with get_readonly_connection(db_path, timeout_sec=timeout_sec) as conn:
            cur = conn.cursor()
            cur.execute(guard.normalized_sql)
            rows = cur.fetchmany(fetch_cap) if fetch_cap else cur.fetchall()
            columns = [desc[0] for desc in (cur.description or [])]
            return ExecutionResult(
                success=True,
                columns=columns,
                rows=rows,
                error=None,
                normalized_sql=guard.normalized_sql,
            )
    except DatasetNotFoundError as exc:
        return ExecutionResult(
            success=False,
            columns=[],
            rows=[],
            error=exc.message,
            normalized_sql=guard.normalized_sql,
        )
    except sqlite3.OperationalError as exc:
        msg = str(exc)
        if "interrupted" in msg.lower():
            msg = f"Query exceeded execution timeout ({timeout_sec:.1f}s)."
        return ExecutionResult(
            success=False,
            columns=[],
            rows=[],
            error=f"SQLite error: {msg}",
            normalized_sql=guard.normalized_sql,
        )
    except sqlite3.Error as exc:
        return ExecutionResult(
            success=False,
            columns=[],
            rows=[],
            error=f"SQLite error: {exc}",
            normalized_sql=guard.normalized_sql,
        )
