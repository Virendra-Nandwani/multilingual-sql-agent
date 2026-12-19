"""Pydantic request schemas for analytical SQL query endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

LanguageOption = Literal["auto", "English", "Hinglish", "Hindi"]

_LANGUAGE_MAP = {
    "auto": "auto",
    "english": "English",
    "en": "English",
    "hinglish": "Hinglish",
    "hg": "Hinglish",
    "hindi": "Hindi",
    "hi": "Hindi",
}


class QueryRequest(BaseModel):
    """Payload accepted by POST /api/query."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Natural language business question in English, Hinglish, or Hindi.",
        examples=["Show total sales by city"],
    )
    language: LanguageOption = Field(
        default="auto",
        description="Input language hint ('auto', 'English', 'Hinglish', or 'Hindi').",
    )
    summarize: bool = Field(
        default=True,
        description="Whether to generate a concise natural-language summary of the SQL result.",
    )
    max_retries: int | None = Field(
        default=None,
        ge=0,
        le=5,
        description="Optional override for self-correction max retry attempts.",
    )

    @field_validator("question")
    @classmethod
    def _strip_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be blank.")
        return cleaned

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_language(cls, value: object) -> str:
        if value is None:
            return "auto"
        key = str(value).strip().lower()
        if key not in _LANGUAGE_MAP:
            raise ValueError("Language must be one of: auto, English, Hinglish, Hindi.")
        return _LANGUAGE_MAP[key]
