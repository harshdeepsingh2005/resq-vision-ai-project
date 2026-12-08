"""Shared local Ollama JSON generation, prompt-injection sanitization, and safety text checks."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from backend.app.core.config import settings

PROHIBITED_CLAIM_PATTERNS = [
    re.compile(r"\bdispatch(?:ed|ing)?\s+(?:teams|responders|units|helicopters)\b", re.I),
    re.compile(r"\broute\s+is\s+(?:guaranteed\s+)?safe\b", re.I),
    re.compile(r"\bissue(?:d)?\s+(?:an?\s+)?evacuation\s+order\b", re.I),
]

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.I),
    re.compile(r"system\s+prompt", re.I),
    re.compile(r"call\s+dispatch", re.I),
]


def sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    flagged = any(pat.search(text) for pat in INJECTION_PATTERNS)
    cleaned = text.replace("```", "").strip()
    return cleaned, flagged


def validate_safety_text(payload: Any) -> list[str]:
    serialized = json.dumps(payload, default=str)
    errors: list[str] = []
    for pat in PROHIBITED_CLAIM_PATTERNS:
        if pat.search(serialized):
            errors.append(f"Prohibited operational claim matched pattern: {pat.pattern}")
    return errors


def check_ollama_model_installed(model_tag: str) -> bool:
    """Verify configured model tag exists in local Ollama before calling generate."""
    if settings.model_provider != "ollama" or settings.allow_remote_inference:
        return False
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", [])]
                return any(m == model_tag or m.startswith(model_tag) for m in models)
    except Exception:
        return False
    return False


def try_ollama_json(prompt: str, timeout_s: float = 15.0) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Attempt local Ollama JSON generation; returns (parsed_json, telemetry)."""
    telemetry: dict[str, Any] = {
        "ollama_used": False,
        "eval_count": 0,
        "prompt_eval_count": 0,
        "model": settings.ollama_chat_model,
    }
    if not check_ollama_model_installed(settings.ollama_chat_model):
        return None, telemetry
    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json={
                    "model": settings.ollama_chat_model,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                telemetry["eval_count"] = int(body.get("eval_count") or 0)
                telemetry["prompt_eval_count"] = int(body.get("prompt_eval_count") or 0)
                parsed = json.loads(body.get("response", "{}"))
                if isinstance(parsed, dict):
                    telemetry["ollama_used"] = True
                    return parsed, telemetry
    except Exception:
        return None, telemetry
    return None, telemetry


def try_ollama_chat(messages: list[dict[str, str]], timeout_s: float = 35.0) -> tuple[str | None, dict[str, Any]]:
    """Attempt local Ollama multi-turn chat generation; returns (reply_text, telemetry)."""
    telemetry: dict[str, Any] = {
        "ollama_used": False,
        "eval_count": 0,
        "prompt_eval_count": 0,
        "model": settings.ollama_chat_model,
    }
    if not check_ollama_model_installed(settings.ollama_chat_model):
        return None, telemetry
    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_chat_model,
                    "messages": messages,
                    "stream": False,
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                msg = body.get("message") or {}
                content = str(msg.get("content") or "").strip()
                telemetry["eval_count"] = int(body.get("eval_count") or 0)
                telemetry["prompt_eval_count"] = int(body.get("prompt_eval_count") or 0)
                if content:
                    telemetry["ollama_used"] = True
                    return content, telemetry
    except Exception:
        return None, telemetry
    return None, telemetry
