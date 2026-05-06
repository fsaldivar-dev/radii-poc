"""REQ-0034: chain(parse_geometry → build_quote) wired into POST /api/jobs/."""
from __future__ import annotations

import json

import pytest
from rest_framework.test import APIClient

from quoting.factories import JobFactory
from quoting.models import Job, Quote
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
    }
}


def test_build_pipeline_returns_chain():
    """`build_pipeline` returns a celery chain (signature) that can be applied."""
    sig = build_pipeline("00000000-0000-0000-0000-000000000000")
    # A chain is a Signature; it should have an `apply_async` method.
    assert hasattr(sig, "apply_async")


def test_post_jobs_runs_full_pipeline_to_done():
    client = APIClient()
    resp = client.post(
        "/api/jobs/",
        data=json.dumps({"payload": VALID_PAYLOAD}),
        content_type="application/json",
    )
    assert resp.status_code == 202, resp.content
    job_id = resp.json()["jobId"]

    job = Job.objects.get(pk=job_id)
    assert job.status == "done"
    assert job.stage == "finished"
    assert job.progress == 100
    assert job.payload.get("metrics")
    assert hasattr(job, "quote")
    assert job.quote.total_price > 0


def test_pipeline_failed_parse_skips_build_quote():
    job = JobFactory(payload={"geometria_2d": {}})  # malformed: missing puntos
    build_pipeline(str(job.id)).apply_async()

    job.refresh_from_db()
    assert job.status == "failed"
    assert not Quote.objects.filter(job=job).exists()


def test_pipeline_e2e_directly_on_factory_job():
    job = JobFactory(payload=VALID_PAYLOAD)
    build_pipeline(str(job.id)).apply_async()

    job.refresh_from_db()
    assert job.status == "done"
    assert job.payload.get("metrics")
    assert job.quote.total_price > 0
    assert job.quote.lead_time_days >= 3


def test_post_jobs_bff_includes_quote_after_pipeline():
    client = APIClient()
    resp = client.post(
        "/api/jobs/",
        data=json.dumps({"payload": VALID_PAYLOAD}),
        content_type="application/json",
    )
    job_id = resp.json()["jobId"]

    # Subsequent GET should now expose the quote in BFF shape.
    resp2 = client.get(f"/api/jobs/{job_id}/")
    body = resp2.json()
    assert body["status"] == "done"
    assert body["quote"] is not None
    assert "totalPrice" in body["quote"]
    assert body["quote"]["leadTimeDays"] >= 3
