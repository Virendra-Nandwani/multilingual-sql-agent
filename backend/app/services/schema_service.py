"""SQLite schema inspection, structured metadata, and cross-lingual glossary helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from backend.app.database.connection import get_readonly_connection
from backend.app.utils.language import (
    CROSS_LINGUAL_GLOSSARY,
    detect_query_language,
    format_glossary,
)

RETAIL_CORE_TABLES = {"customers", "products", "orders", "order_items"}

__all__ = [
    "CROSS_LINGUAL_GLOSSARY",
    "detect_query_language",
    "format_glossary",
    "inspect_sqlite_schema",
    "get_structured_schema",
]


def _quote_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def inspect_sqlite_schema(db_path: str | Path, sample_rows: int = 3) -> str:
    """Return a prompt-ready schema summary with columns, FKs, date range, and sample values."""
    with get_readonly_connection(db_path) as conn:
        cur = conn.cursor()

        tables = [
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        ]

        sections: List[str] = []
        for table in tables:
            qt = _quote_ident(table)
            cols = cur.execute(f"PRAGMA table_info({qt});").fetchall()
            fks = cur.execute(f"PRAGMA foreign_key_list({qt});").fetchall()

            col_lines = [f"  - {c[1]} ({c[2]}){' [PK]' if c[5] else ''}" for c in cols]
            fk_lines = [f"  - FK: {fk[3]} -> {fk[2]}.{fk[4]}" for fk in fks]

            sample_data = cur.execute(f"SELECT * FROM {qt} LIMIT ?;", (int(sample_rows),)).fetchall()
            col_names = [c[1] for c in cols]

            categorical_hints: List[str] = []
            for col_name, col_type in [(c[1], (c[2] or "").upper()) for c in cols]:
                if "TEXT" in col_type or "CHAR" in col_type:
                    qc = _quote_ident(col_name)
                    vals = [
                        r[0]
                        for r in cur.execute(
                            f"SELECT DISTINCT {qc} FROM {qt} WHERE {qc} IS NOT NULL LIMIT 16;"
                        ).fetchall()
                    ]
                    if 1 <= len(vals) <= 15:
                        categorical_hints.append(f"  - {col_name} values: {vals}")

            block = [f"TABLE {table}:"]
            block.extend(col_lines)
            block.extend(fk_lines)
            block.extend(categorical_hints)
            if sample_data:
                block.append(f"  - Sample columns: {col_names}")
                for row in sample_data:
                    block.append(f"    {row}")
            sections.append("\n".join(block))

        for table in tables:
            qt = _quote_ident(table)
            col_names = [c[1] for c in cur.execute(f"PRAGMA table_info({qt});").fetchall()]
            for candidate in ("order_date", "date", "created_at"):
                if candidate in col_names:
                    qc = _quote_ident(candidate)
                    min_d, max_d = cur.execute(
                        f"SELECT MIN({qc}), MAX({qc}) FROM {qt};"
                    ).fetchone()
                    sections.append(f"DATE_RANGE ({table}.{candidate}): {min_d} to {max_d}")

    return "\n\n".join(sections)


def get_structured_schema(db_path: str | Path, sample_rows: int = 3) -> Dict[str, Any]:
    """Return JSON-serializable database schema metadata for REST API consumers."""
    resolved = Path(db_path).resolve()
    tables_meta: List[Dict[str, Any]] = []
    date_ranges: List[Dict[str, Any]] = []

    with get_readonly_connection(resolved) as conn:
        cur = conn.cursor()
        table_names = [
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        ]

        for table in table_names:
            qt = _quote_ident(table)
            row_count = int(cur.execute(f"SELECT COUNT(*) FROM {qt};").fetchone()[0])
            cols = cur.execute(f"PRAGMA table_info({qt});").fetchall()
            fks = cur.execute(f"PRAGMA foreign_key_list({qt});").fetchall()

            col_names = [c[1] for c in cols]
            columns_info = [
                {
                    "name": c[1],
                    "type": c[2] or "TEXT",
                    "nullable": not bool(c[3]),
                    "default_value": c[4],
                    "primary_key": bool(c[5]),
                }
                for c in cols
            ]
            fk_info = [
                {
                    "column": fk[3],
                    "referenced_table": fk[2],
                    "referenced_column": fk[4],
                }
                for fk in fks
            ]

            categorical_values: Dict[str, List[Any]] = {}
            for col_name, col_type in [(c[1], (c[2] or "").upper()) for c in cols]:
                if "TEXT" in col_type or "CHAR" in col_type:
                    qc = _quote_ident(col_name)
                    vals = [
                        r[0]
                        for r in cur.execute(
                            f"SELECT DISTINCT {qc} FROM {qt} WHERE {qc} IS NOT NULL LIMIT 16;"
                        ).fetchall()
                    ]
                    if 1 <= len(vals) <= 15:
                        categorical_values[col_name] = vals

            raw_samples = cur.execute(f"SELECT * FROM {qt} LIMIT ?;", (int(sample_rows),)).fetchall()
            sample_dicts = [dict(zip(col_names, row)) for row in raw_samples]

            tables_meta.append(
                {
                    "name": table,
                    "row_count": row_count,
                    "columns": columns_info,
                    "foreign_keys": fk_info,
                    "categorical_values": categorical_values,
                    "sample_rows": sample_dicts,
                }
            )

            for candidate in ("order_date", "date", "created_at"):
                if candidate in col_names:
                    qc = _quote_ident(candidate)
                    min_d, max_d = cur.execute(
                        f"SELECT MIN({qc}), MAX({qc}) FROM {qt};"
                    ).fetchone()
                    date_ranges.append(
                        {
                            "table": table,
                            "column": candidate,
                            "min_date": min_d,
                            "max_date": max_d,
                        }
                    )

    is_retail = RETAIL_CORE_TABLES.issubset(set(table_names))
    return {
        "database_name": resolved.name,
        "table_count": len(tables_meta),
        "is_retail_schema": is_retail,
        "tables": tables_meta,
        "date_ranges": date_ranges,
        "glossary": dict(CROSS_LINGUAL_GLOSSARY),
        "schema_text": inspect_sqlite_schema(resolved, sample_rows=sample_rows),
    }
