"""Tests for Ollama client (REQ-0040). Mocks `requests` — no real HTTP."""
import json
from unittest.mock import patch, MagicMock

import pytest
import requests

from quoting.services import ollama_client
from quoting.services.ollama_client import (
    extract_requirements,
    OllamaTimeout,
    OllamaInvalidResponse,
    OllamaUnavailable,
)


def _mk_response(payload, status=200):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = payload
    resp.raise_for_status = MagicMock()
    return resp


@patch("quoting.services.ollama_client.requests.post")
def test_extract_requirements_sends_correct_payload(mock_post):
    mock_post.return_value = _mk_response(
        {"response": json.dumps({
            "material": "aluminio 6061-T6",
            "tolerance_mm": 0.05,
            "finish": "anodizado negro",
            "deadline": "2026-06-01",
            "urgency": "high",
        })}
    )

    result = extract_requirements("Necesito una pieza de aluminio 6061-T6, tol 0.05, anodizado negro, urgente para 2026-06-01")

    assert mock_post.call_count == 1
    args, kwargs = mock_post.call_args
    # URL ends with /api/generate
    url = args[0] if args else kwargs.get("url")
    assert url.endswith("/api/generate")
    body = kwargs["json"]
    from quoting.services import ollama_client as _oc
    assert body["model"] == _oc.OLLAMA_MODEL
    assert body["format"] == "json"
    assert body["stream"] is False
    assert "prompt" in body and "Necesito una pieza" in body["prompt"]
    assert kwargs.get("timeout") == _oc.OLLAMA_TIMEOUT

    assert result == {
        "material": "aluminio 6061-T6",
        "tolerance_mm": 0.05,
        "finish": "anodizado negro",
        "deadline": "2026-06-01",
        "urgency": "high",
    }


@patch("quoting.services.ollama_client.requests.post")
def test_extract_requirements_fills_missing_keys_with_none(mock_post):
    mock_post.return_value = _mk_response(
        {"response": json.dumps({"material": "acero 1018"})}
    )
    result = extract_requirements("acero 1018 sin más detalles")
    assert result == {
        "material": "acero 1018",
        "tolerance_mm": None,
        "finish": None,
        "deadline": None,
        "urgency": None,
    }


@patch("quoting.services.ollama_client.requests.post")
def test_timeout_raises_ollama_timeout(mock_post):
    mock_post.side_effect = requests.exceptions.Timeout("timeout")
    with pytest.raises(OllamaTimeout):
        extract_requirements("texto cualquiera")
    # con 2 retries → 3 intentos totales
    assert mock_post.call_count == 3


@patch("quoting.services.ollama_client.requests.post")
def test_connection_error_raises_ollama_unavailable(mock_post):
    mock_post.side_effect = requests.exceptions.ConnectionError("nope")
    with pytest.raises(OllamaUnavailable):
        extract_requirements("texto")
    assert mock_post.call_count == 3


@patch("quoting.services.ollama_client.requests.post")
def test_invalid_json_raises_invalid_response_with_raw(mock_post):
    raw = "esto no es json {{{"
    mock_post.return_value = _mk_response({"response": raw})
    with pytest.raises(OllamaInvalidResponse) as exc:
        extract_requirements("texto")
    # raw incluido en la excepción
    assert raw in str(exc.value)
    # invalid response NO hace retry
    assert mock_post.call_count == 1


@patch("quoting.services.ollama_client.requests.post")
def test_response_missing_response_key_invalid(mock_post):
    mock_post.return_value = _mk_response({"foo": "bar"})
    with pytest.raises(OllamaInvalidResponse):
        extract_requirements("texto")


@patch("quoting.services.ollama_client.time.sleep", return_value=None)
@patch("quoting.services.ollama_client.requests.post")
def test_retry_then_success(mock_post, _sleep):
    ok = _mk_response({"response": json.dumps({"material": "x"})})
    mock_post.side_effect = [
        requests.exceptions.Timeout("t1"),
        ok,
    ]
    result = extract_requirements("texto")
    assert result["material"] == "x"
    assert mock_post.call_count == 2


def test_env_vars_override(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://custom:9999")
    monkeypatch.setenv("OLLAMA_MODEL", "mistral:7b")
    monkeypatch.setenv("OLLAMA_TIMEOUT", "5")

    # reload to re-read env
    import importlib
    importlib.reload(ollama_client)

    with patch.object(ollama_client, "requests") as mock_req:
        mock_req.post.return_value = _mk_response(
            {"response": json.dumps({"material": "x"})}
        )
        # exceptions module reused
        mock_req.exceptions = requests.exceptions
        ollama_client.extract_requirements("hola")
        args, kwargs = mock_req.post.call_args
        url = args[0] if args else kwargs.get("url")
        assert url == "http://custom:9999/api/generate"
        assert kwargs["json"]["model"] == "mistral:7b"
        assert kwargs["timeout"] == 5

    # restore defaults for other tests
    monkeypatch.delenv("OLLAMA_URL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_TIMEOUT", raising=False)
    importlib.reload(ollama_client)
