"""SQLite schema inspection, sample row formatting, and cross-lingual business glossary."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Dict, List


# Common Hindi / Hinglish retail & analytics mappings to help cross-lingual grounding
CROSS_LINGUAL_GLOSSARY: Dict[str, str] = {
    "bikri / becha / sales / kamai / revenue": "orders.total_amount, order_items.line_total (use orders.status = 'Completed' for realized sales unless user asks for cancelled/returned)",
    "munafa / profit / fayda": "SUM((products.unit_price - products.cost_price) * order_items.quantity)",
    "grahak / customer / kharidar": "customers (name, city, state, tier)",
    "shehar / city": "customers.city",
    "rajya / state": "customers.state",
    "samaan / product / item": "products (product_name, category, unit_price)",
    "shreni / category": "products.category",
    "keemat / daam / price": "products.unit_price",
    "matra / quantity / kitne": "order_items.quantity or COUNT(orders.order_id)",
    "bhugtan / payment": "orders.payment_method",
    "radd / cancelled": "orders.status = 'Cancelled'",
    "wapas / returned": "orders.status = 'Returned'",
    "pichla mahina / last month": "Relative to MAX(order_date) in orders (or current reference date in DB)",
    "pichle 3 mahine / last 3 months": "DATE(MAX(order_date), '-3 months') to MAX(order_date)",
    "sabse zyada / highest / top": "ORDER BY ... DESC LIMIT ...",
    "sabse kam / lowest": "ORDER BY ... ASC LIMIT ...",
}


def detect_query_language(text: str) -> str:
    """Detect whether a user query is Hindi (Devanagari), Hinglish, or English."""
    if re.search(r"[\u0900-\u097F]", text):
        return "Hindi"

    lowered = f" {text.lower()} "
    hinglish_markers = [
        " kya ", " kitna ", " kitne ", " kitni ", " kaun ", " kis ", " kaha ",
        " kahan ", " sabse ", " zyada ", " kam ", " pichle ", " pichla ", " mahine ",
        " mahina ", " saal ", " bikri ", " grahak ", " shehar ", " batao ", " dikhao ",
        " hai ", " hain ", " hua ", " hui ", " hue ", " mein ", " me ", " aur ", " ke ",
        " ka ", " ki ", " se ", " ko ", " par ",
    ]
    hits = sum(1 for m in hinglish_markers if m in lowered)
    if hits >= 2:
        return "Hinglish"
    return "English"


def inspect_sqlite_schema(db_path: str | Path, sample_rows: int = 3) -> str:
    """Return a prompt-ready schema summary with columns, FKs, date range, and sample values."""
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    tables = [
        row[0]
        for row in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
    ]

    sections: List[str] = []
    for table in tables:
        cols = cur.execute(f'PRAGMA table_info("{table}");').fetchall()
        fks = cur.execute(f'PRAGMA foreign_key_list("{table}");').fetchall()

        col_lines = [f"  - {c[1]} ({c[2]}){' [PK]' if c[5] else ''}" for c in cols]
        fk_lines = [f"  - FK: {fk[3]} -> {fk[2]}.{fk[4]}" for fk in fks]

        # Include sample rows and distinct values for low-cardinality text columns
        sample_data = cur.execute(f'SELECT * FROM "{table}" LIMIT {sample_rows};').fetchall()
        col_names = [c[1] for c in cols]

        categorical_hints: List[str] = []
        for col_name, col_type in [(c[1], (c[2] or "").upper()) for c in cols]:
            if "TEXT" in col_type or "CHAR" in col_type:
                vals = [
                    r[0]
                    for r in cur.execute(
                        f'SELECT DISTINCT "{col_name}" FROM "{table}" WHERE "{col_name}" IS NOT NULL LIMIT 16;'
                    ).fetchall()
                ]
                # Only show if compact (categorical / 12-month period hint)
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

    # Add date anchor if an order_date column exists so relative time queries are unambiguous
    for table in tables:
        col_names = [c[1] for c in cur.execute(f'PRAGMA table_info("{table}");').fetchall()]
        for candidate in ("order_date", "date", "created_at"):
            if candidate in col_names:
                min_d, max_d = cur.execute(
                    f'SELECT MIN("{candidate}"), MAX("{candidate}") FROM "{table}";'
                ).fetchone()
                sections.append(f"DATE_RANGE ({table}.{candidate}): {min_d} to {max_d}")

    conn.close()
    return "\n\n".join(sections)


def format_glossary() -> str:
    """Format the cross-lingual glossary for system prompts."""
    lines = ["CROSS-LINGUAL TERM MAPPINGS (Hindi/Hinglish -> Schema):"]
    for src, target in CROSS_LINGUAL_GLOSSARY.items():
        lines.append(f"  - {src} => {target}")
    return "\n".join(lines)
