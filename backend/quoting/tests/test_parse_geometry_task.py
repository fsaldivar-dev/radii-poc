"""REQ-0031: parse_geometry task — computes metrics, updates progress, fails gracefully."""
from __future__ import annotations

from unittest.mock import patch

import pytest

from quoting.factories import JobFactory
from quoting.models import Job
from quoting.tasks import parse_geometry


pytestmark = pytest.mark.django_db


SQUARE_PAYLOAD = {
    "geometria_2d": {
        "puntos_silueta": [
            {"x": 0.0, "y": 0.0, "segmento": "linea"},
            {"x": 10.0, "y": 0.0, "segmento": "linea"},
            {"x": 10.0, "y": 5.0, "segmento": "linea"},
            {"x": 0.0, "y": 5.0, "segmento": "linea"},
        ],
        "patron_rosca": {"vueltas": 4, "longitud_mm": 8.0, "paso_mm": 2.0},
    }
}


def test_parse_geometry_routed_to_cpu_heavy():
    from django.conf import settings

    routes = settings.CELERY_TASK_ROUTES
    assert routes["quoting.tasks.parse_*"]["queue"] == "cpu_heavy"


def test_parse_geometry_persists_metrics():
    job = JobFactory(payload=SQUARE_PAYLOAD)
    parse_geometry(str(job.id))

    job.refresh_from_db()
    metrics = job.payload["metrics"]
    assert metrics["area"] == pytest.approx(50.0)
    assert metrics["perimeter"] == pytest.approx(30.0)
    assert "bbox" in metrics
    assert metrics["segments_count"] == 4
    assert metrics["thread"]["has_thread"] is True
    assert metrics["thread"]["density"] == pytest.approx(0.5)


def test_parse_geometry_progress_0_to_60():
    job = JobFactory(payload=SQUARE_PAYLOAD, stage="queued", progress=0)

    parse_geometry(str(job.id))

    job.refresh_from_db()
    assert job.stage == "parsing"
    assert job.progress == 60
    assert job.status != "failed"


def test_parse_geometry_malformed_marks_failed_no_raise():
    # Missing geometria_2d.puntos_silueta — should fail gracefully.
    job = JobFactory(payload={"geometria_2d": {}})

    # Must NOT raise out to the worker.
    result = parse_geometry(str(job.id))

    job.refresh_from_db()
    assert job.status == "failed"
    assert job.error_message
    # Returns sentinel so chain can short-circuit
    assert result != "ok"


def test_parse_geometry_completely_empty_payload_marks_failed():
    job = JobFactory(payload={})
    parse_geometry(str(job.id))

    job.refresh_from_db()
    assert job.status == "failed"
    assert job.error_message


def test_parse_geometry_returns_ok_on_success():
    job = JobFactory(payload=SQUARE_PAYLOAD)
    result = parse_geometry(str(job.id))
    assert result == "ok"


def test_parse_geometry_eager_via_delay(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    job = JobFactory(payload=SQUARE_PAYLOAD)
    parse_geometry.delay(str(job.id)).get(timeout=2)
    job.refresh_from_db()
    assert "metrics" in job.payload
    assert job.progress == 60
