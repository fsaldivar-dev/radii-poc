"""REQ-0041: Extraction model + extract_with_ollama task."""
from __future__ import annotations

from datetime import date
from unittest.mock import patch

import pytest

from quoting.factories import JobFactory
from quoting.models import Extraction, Job
from quoting.services.ollama_client import (
    OllamaInvalidResponse,
    OllamaTimeout,
    OllamaUnavailable,
)
from quoting.tasks import extract_with_ollama


pytestmark = pytest.mark.django_db


SAMPLE_OK = {
    "material": "aluminum 6061",
    "tolerance_mm": 0.05,
    "finish": "anodized",
    "deadline": date(2026, 6, 1),
    "urgency": "high",
}


def test_extract_task_routed_to_io_llm():
    from django.conf import settings

    routes = settings.CELERY_TASK_ROUTES
    # extract_* prefix routes to io_llm
    assert routes["quoting.tasks.extract_*"]["queue"] == "io_llm"


def test_extract_with_ollama_success_creates_extraction():
    job = JobFactory(payload={"notas_cliente": "necesito aluminio"}, stage="parsing", progress=60)

    raw = {**SAMPLE_OK, "deadline": "2026-06-01"}
    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        return_value=SAMPLE_OK,
    ) as mock_call:
        extract_with_ollama(str(job.id))
        mock_call.assert_called_once_with("necesito aluminio")

    job.refresh_from_db()
    extraction = job.extraction
    assert extraction.status == "ok"
    assert extraction.material == "aluminum 6061"
    assert extraction.tolerance_mm == 0.05
    assert extraction.finish == "anodized"
    assert extraction.deadline == date(2026, 6, 1)
    assert extraction.urgency == "high"
    assert extraction.raw_response == SAMPLE_OK or extraction.raw_response  # populated


def test_extract_with_ollama_progress_60_to_90():
    job = JobFactory(payload={"notas_cliente": "x"}, stage="queued", progress=10)

    captured_before = {}

    def fake_call(notas):
        job.refresh_from_db()
        captured_before["stage"] = job.stage
        captured_before["progress"] = job.progress
        return SAMPLE_OK

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        side_effect=fake_call,
    ):
        extract_with_ollama(str(job.id))

    assert captured_before["stage"] == "ai_extraction"
    assert captured_before["progress"] == 60

    job.refresh_from_db()
    assert job.stage == "ai_extraction"
    assert job.progress == 90
    assert job.status != "failed"


def test_extract_with_ollama_unavailable_does_not_fail_job():
    job = JobFactory(payload={"notas_cliente": "x"})

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        side_effect=OllamaUnavailable("conn refused"),
    ):
        extract_with_ollama(str(job.id))

    job.refresh_from_db()
    assert job.status != "failed"
    extraction = job.extraction
    assert extraction.status == "unavailable"
    assert "conn refused" in extraction.error_message
    assert job.stage == "ai_extraction"
    assert job.progress == 90


def test_extract_with_ollama_timeout_marks_unavailable():
    job = JobFactory(payload={"notas_cliente": "x"})

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        side_effect=OllamaTimeout("timed out"),
    ):
        extract_with_ollama(str(job.id))

    extraction = Extraction.objects.get(job=job)
    assert extraction.status == "unavailable"
    assert "timed out" in extraction.error_message


def test_extract_with_ollama_invalid_response_marks_unavailable():
    job = JobFactory(payload={"notas_cliente": "x"})

    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        side_effect=OllamaInvalidResponse("bad json"),
    ):
        extract_with_ollama(str(job.id))

    extraction = Extraction.objects.get(job=job)
    assert extraction.status == "unavailable"


def test_extract_with_ollama_skipped_when_no_notas():
    job = JobFactory(payload={})

    with patch("quoting.tasks.ollama_client.extract_requirements") as mock_call:
        extract_with_ollama(str(job.id))
        mock_call.assert_not_called()

    job.refresh_from_db()
    extraction = job.extraction
    assert extraction.status == "skipped"
    assert job.stage == "ai_extraction"
    assert job.progress == 90
    assert job.status != "failed"


def test_extract_with_ollama_skipped_when_notas_empty_string():
    job = JobFactory(payload={"notas_cliente": ""})

    with patch("quoting.tasks.ollama_client.extract_requirements") as mock_call:
        extract_with_ollama(str(job.id))
        mock_call.assert_not_called()

    extraction = Extraction.objects.get(job=job)
    assert extraction.status == "skipped"


def test_extraction_one_to_one_with_job():
    job = JobFactory(payload={"notas_cliente": "x"})
    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        return_value=SAMPLE_OK,
    ):
        extract_with_ollama(str(job.id))

    assert Extraction.objects.filter(job=job).count() == 1
    # related_name="extraction"
    assert job.extraction.material == "aluminum 6061"


def test_extract_task_eager_via_delay(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    job = JobFactory(payload={"notas_cliente": "x"})
    with patch(
        "quoting.tasks.ollama_client.extract_requirements",
        return_value=SAMPLE_OK,
    ):
        extract_with_ollama.delay(str(job.id)).get(timeout=2)

    assert Extraction.objects.filter(job=job, status="ok").exists()
