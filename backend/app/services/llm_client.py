"""Lightweight Groq OpenAI-compatible client with model discovery and telemetry."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Dict, List, Protocol

import requests

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
FALLBACK_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]
DEFAULT_GROQ_MODEL = FALLBACK_GROQ_MODELS[0]
_NON_CHAT_HINTS = ("whisper", "orpheus", "tts", "playai", "guard", "safeguard")


@dataclass
class LLMResponse:
    content: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class LLMBackend(Protocol):
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        ...


def _redact_secret(text: str, secret: str) -> str:
    """Ensure API key never leaks inside error messages."""
    if secret and secret in text:
        return text.replace(secret, "[REDACTED]")
    return text


def list_groq_models(api_key: str, timeout_sec: float = 10.0) -> List[str]:
    """Fetch active chat-capable model IDs accessible to the provided Groq API key."""
    key = (api_key or "").strip()
    if not key:
        return list(FALLBACK_GROQ_MODELS)

    resp = requests.get(
        GROQ_MODELS_URL,
        headers={"Authorization": f"Bearer {key}"},
        timeout=timeout_sec,
    )
    if resp.status_code != 200:
        safe_body = _redact_secret(resp.text[:300], key)
        raise RuntimeError(f"Failed to list Groq models ({resp.status_code}): {safe_body}")

    raw_ids = [
        item["id"]
        for item in resp.json().get("data", [])
        if isinstance(item, dict) and item.get("id")
    ]
    chat_ids = [
        mid
        for mid in raw_ids
        if not any(hint in mid.lower() for hint in _NON_CHAT_HINTS)
    ]
    if not chat_ids:
        chat_ids = raw_ids

    # Put known strong SQL/reasoning models first while preserving all other accessible models
    priority = {mid: idx for idx, mid in enumerate(FALLBACK_GROQ_MODELS)}
    return sorted(chat_ids, key=lambda m: (priority.get(m, len(priority)), m))


def resolve_groq_model(api_key: str, preferred: str | None = None) -> str:
    """Return preferred model if accessible to this key, otherwise pick top available model."""
    candidate = (preferred or os.getenv("GROQ_MODEL") or "").strip()
    try:
        available = list_groq_models(api_key)
    except Exception:
        return candidate or DEFAULT_GROQ_MODEL

    if candidate and candidate in available:
        return candidate
    return available[0] if available else (candidate or DEFAULT_GROQ_MODEL)


class GroqClient:
    """Minimal Groq Chat Completions client using requests."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_sec: float = 45.0,
    ) -> None:
        self.api_key = (api_key if api_key is not None else (os.getenv("GROQ_API_KEY") or "")).strip()
        if not self.api_key:
            raise ValueError(
                "GROQ_API_KEY is missing. Set it in your environment or pass api_key explicitly."
            )
        explicit_model = (model if model is not None else (os.getenv("GROQ_MODEL") or "")).strip()
        self.model = explicit_model or resolve_groq_model(self.api_key)
        self.timeout_sec = timeout_sec

    def _post_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        json_mode: bool,
    ) -> tuple[requests.Response, float]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 1024,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        t0 = time.perf_counter()
        resp = requests.post(
            GROQ_API_URL,
            headers=headers,
            json=payload,
            timeout=self.timeout_sec,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return resp, latency_ms

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> LLMResponse:
        resp, latency_ms = self._post_chat(messages, temperature, json_mode)

        # Some models do not support response_format=json_object; retry once without it
        if resp.status_code == 400 and json_mode and "response_format" in resp.text.lower():
            resp, latency_ms = self._post_chat(messages, temperature, json_mode=False)

        if resp.status_code != 200:
            safe_body = _redact_secret(resp.text[:400], self.api_key)
            raise RuntimeError(f"Groq API error ({resp.status_code}): {safe_body}")

        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return LLMResponse(
            content=content,
            latency_ms=latency_ms,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
            total_tokens=int(usage.get("total_tokens", 0)),
        )
