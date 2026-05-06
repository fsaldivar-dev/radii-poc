"""REQ-0042: chain(parse_geometry → extract_with_ollama → build_quote).

Validates that:
- The full pipeline runs end-to-end with Ollama mocked OK.
- If Ollama is unavailable, extraction.status="unavailable" but quote still computed.
- If parse fails, neither extraction nor quote are created.
"""
from __future__ import annotations

from datetime import date
from unittest.mock import patch

import pytest

from quoting.factories import JobFactory
from quoting.models import Extraction, Job, Quote
from quoting.services.ollama_client import OllamaUnavailable
from quoting.tasks import build_pipeline


pytestmark = pytest.mark.django_db


VALID_PAYLOAD = {
    "geometria_2d": {
        "puntos_silueta": [
            {"x": 0.0, "y": 0.0, "segmento": "linea"},
            {"x": 10.0, "y": 0.0, "segmento": "linea"},
            {"x": 10.0, "y": 5.0, "segmento": "linea"},
            {"x": 0.0, "y": 5.0, "segmento": "linea"},
        ]
    },
    "notas_cliente": "necesito aluminio 6061 anodizado, urgencia alta, tolerancia 0.05",
}

OLLAMA_OK_DATA = {
    "material": "aluminio 6061",
    "tolerance_mm": 0.05,
    "finish": "anodizado",
    "deadline": date(2026, 6, 1),
    "urgency": "high",
}


def test_pipeline_with_ollama_ok_creates_extraction_and_quote():
    job = JobFactory(payload=VALID_PAYLOAD)

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        return_value=OLLAMA_OK_DATA,
    ):
        build_pipeline(str(job.id)).apply_async()

    job.refresh_from_db()
    assert job.status == "done"
    assert job.stage == "finished"
    assert job.progress == 100

    extraction = Extraction.objects.get(job=job)
    assert extraction.status == "ok"
    assert extraction.material == "aluminio 6061"

    assert hasattr(job, "quote")
    assert job.quote.total_price > 0


def test_pipeline_with_ollama_unavailable_still_produces_quote():
    job = JobFactory(payload=VALID_PAYLOAD)

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        side_effect=OllamaUnavailable("conn refused"),
    ):
        build_pipeline(str(job.id)).apply_async()

    job.refresh_from_db()
    assert job.status == "done"

    extraction = Extraction.objects.get(job=job)
    assert extraction.status == "unavailable"

    # Quote still exists with default-material pricing.
    assert hasattr(job, "quote")
    assert job.quote.total_price > 0


def test_pipeline_parse_fail_skips_extraction_and_quote():
    # Malformed payload — parse_geometry will mark the job failed.
    job = JobFactory(payload={"geometria_2d": {}})

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        return_value=OLLAMA_OK_DATA,
    ) as mock_call:
        build_pipeline(str(job.id)).apply_async()
        # extract_with_ollama must short-circuit before calling Ollama.
        mock_call.assert_not_called()

    job.refresh_from_db()
    assert job.status == "failed"
    assert not Extraction.objects.filter(job=job).exists()
    assert not Quote.objects.filter(job=job).exists()
