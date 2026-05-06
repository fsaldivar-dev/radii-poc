"""Thin Ollama HTTP client (REQ-0040).

Standalone — no Django imports. Exposes `extract_requirements(notas)` which
calls Ollama's `/api/generate` endpoint with `format: "json"` and parses the
response into a normalized dict.
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

import requests


logger = logging.getLogger(__name__)


# --- Config (env-driven, re-read on module import) ----------------------------
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://ollama:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "30"))

MAX_RETRIES = 2  # additional retries for transient errors -> 3 total attempts
BACKOFF_BASE = 0.5  # seconds

EXPECTED_KEYS = ("material", "tolerance_mm", "finish", "deadline", "urgency")


# --- Exceptions ---------------------------------------------------------------
class OllamaError(Exception):
    """Base exception for Ollama client errors."""


class OllamaTimeout(OllamaError):
    """Request to Ollama timed out (after retries)."""


class OllamaUnavailable(OllamaError):
    """Ollama server unreachable / connection error (after retries)."""


class OllamaInvalidResponse(OllamaError):
    """Ollama returned a payload that could not be parsed as expected JSON."""

    def __init__(self, message: str, raw: str = ""):
        self.raw = raw
        full = f"{message} | raw={raw!r}" if raw else message
        super().__init__(full)


# --- Prompt -------------------------------------------------------------------
_PROMPT_TEMPLATE = """Extrae del siguiente texto en español los siguientes campos como JSON:
- material (string, ej: "aluminio 6061-T6", "acero 1018", null si no se menciona)
- tolerance_mm (float, ej: 0.05, null si no se menciona)
- finish (string, ej: "anodizado negro", null si no se menciona)
- deadline (fecha ISO YYYY-MM-DD, null si no se menciona)
- urgency ("low", "normal", "high")

Responde SOLO con JSON válido, sin explicación.

Texto: {notas}
"""


def _build_prompt(notas: str) -> str:
    return _PROMPT_TEMPLATE.format(notas=notas)


# --- HTTP layer ---------------------------------------------------------------
def _post_with_retry(url: str, payload: dict[str, Any], timeout: int) -> dict:
    """POST with exponential backoff on Timeout / ConnectionError.

    Does NOT retry on invalid response — that's a deterministic problem.
    """
    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = requests.post(url, json=payload, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.Timeout as e:
            last_exc = e
            logger.warning("Ollama timeout (attempt %d/%d)", attempt + 1, MAX_RETRIES + 1)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE * (2 ** attempt))
                continue
            raise OllamaTimeout(f"Ollama timed out after {MAX_RETRIES + 1} attempts") from e
        except requests.exceptions.ConnectionError as e:
            last_exc = e
            logger.warning("Ollama connection error (attempt %d/%d)", attempt + 1, MAX_RETRIES + 1)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE * (2 ** attempt))
                continue
            raise OllamaUnavailable(f"Ollama unavailable after {MAX_RETRIES + 1} attempts") from e
    # Defensive — loop should always return or raise above.
    raise OllamaError(f"Unexpected exit from retry loop: {last_exc}")


# --- Public API ---------------------------------------------------------------
def extract_requirements(notas: str) -> dict:
    """Extract structured requirements from free-form Spanish notes.

    Returns a dict with keys: material, tolerance_mm, finish, deadline, urgency.
    Missing keys in the LLM response are filled with None.
    """
    url = f"{OLLAMA_URL.rstrip('/')}/api/generate"
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": _build_prompt(notas),
        "format": "json",
        "stream": False,
    }

    raw = _post_with_retry(url, payload, OLLAMA_TIMEOUT)

    if not isinstance(raw, dict) or "response" not in raw:
        raise OllamaInvalidResponse(
            "Ollama response missing 'response' field",
            raw=json.dumps(raw)[:500] if raw is not None else "",
        )

    response_str = raw["response"]
    try:
        parsed = json.loads(response_str)
    except (ValueError, TypeError) as e:
        raise OllamaInvalidResponse(
            f"Ollama 'response' is not valid JSON: {e}",
            raw=str(response_str),
        ) from e

    if not isinstance(parsed, dict):
        raise OllamaInvalidResponse(
            "Parsed JSON is not an object",
            raw=str(response_str),
        )

    return {key: parsed.get(key) for key in EXPECTED_KEYS}
