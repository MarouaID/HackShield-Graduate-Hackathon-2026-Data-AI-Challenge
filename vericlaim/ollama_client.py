"""Small standard-library client for the local Ollama chat API."""

from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaError(RuntimeError):
    """Raised when Ollama cannot provide a valid response."""


def _as_bool(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def ollama_enabled() -> bool:
    return _as_bool(os.environ.get("VERICLAIM_OLLAMA_ENABLED"))


def chat_json(
    messages: list[dict[str, str]],
    response_schema: dict[str, Any],
    *,
    base_url: str | None = None,
    model: str | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Call Ollama and parse the JSON object returned by the model."""
    root = (base_url or os.environ.get("VERICLAIM_OLLAMA_URL", "http://127.0.0.1:11434")).rstrip("/")
    endpoint = root if root.endswith("/api/chat") else f"{root}/api/chat"
    selected_model = model or os.environ.get("VERICLAIM_OLLAMA_MODEL", "qwen2.5:3b")
    timeout_seconds = timeout
    if timeout_seconds is None:
        timeout_seconds = float(os.environ.get("VERICLAIM_OLLAMA_TIMEOUT_SECONDS", "30"))
    payload = {
        "model": selected_model,
        "messages": messages,
        "stream": False,
        "format": response_schema,
        "options": {"temperature": 0},
    }
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read().decode("utf-8")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise OllamaError(f"Ollama request failed: {exc}") from exc
    try:
        envelope = json.loads(raw)
        content = envelope["message"]["content"]
        result = json.loads(content) if isinstance(content, str) else content
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise OllamaError("Ollama returned an invalid JSON chat response") from exc
    if not isinstance(result, dict):
        raise OllamaError("Ollama response must be a JSON object")
    return result
