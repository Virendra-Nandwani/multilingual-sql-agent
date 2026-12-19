"""Cross-lingual glossary and language detection utilities (English / Hinglish / Hindi)."""

from __future__ import annotations

import re
from typing import Dict

SUPPORTED_LANGUAGES = ("English", "Hinglish", "Hindi")
LANGUAGE_ALIASES = {
    "auto": "auto",
    "english": "English",
    "en": "English",
    "hinglish": "Hinglish",
    "hg": "Hinglish",
    "hindi": "Hindi",
    "hi": "Hindi",
}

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
    hits = sum(1 for marker in hinglish_markers if marker in lowered)
    if hits >= 2:
        return "Hinglish"
    return "English"


def resolve_query_language(question: str, requested_language: str | None = "auto") -> str:
    """Normalize an explicit language hint or auto-detect from the question text."""
    normalized_key = (requested_language or "auto").strip().lower()
    mapped = LANGUAGE_ALIASES.get(normalized_key, "auto")
    if mapped == "auto":
        return detect_query_language(question)
    return mapped


def format_glossary() -> str:
    """Format the cross-lingual glossary for system prompts."""
    lines = ["CROSS-LINGUAL TERM MAPPINGS (Hindi/Hinglish -> Schema):"]
    for src, target in CROSS_LINGUAL_GLOSSARY.items():
        lines.append(f"  - {src} => {target}")
    return "\n".join(lines)
