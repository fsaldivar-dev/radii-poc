"""Tests for GET /api/jobs/{id}/ — polling endpoint."""
from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from quoting.factories import JobFactory


@pytest.mark.django_db
def test_get_job_pending_returns_bff_payload():
    job = JobFactory(status="pending", stage="queued", progress=0)
    resp = APIClient().get(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["jobId"] == str(job.id)
    assert body["status"] == "pending"
    assert body["stage"] == "queued"
    assert body["nextPollMs"] == 1000
    assert [s["state"] for s in body["stages"]] == ["pending", "pending", "pending"]


@pytest.mark.django_db
def test_get_job_processing_parsing_60pct():
    job = JobFactory(status="processing", stage="parsing", progress=60)
    resp = APIClient().get(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["progressPct"] == 60
    assert body["progressLabel"] == "Procesando geometría"
    assert body["stages"][0]["state"] == "active"
    assert body["nextPollMs"] == 500


@pytest.mark.django_db
def test_get_job_done_includes_no_quote_when_unrelated():
    job = JobFactory(status="done", stage="finished", progress=100)
    resp = APIClient().get(f"/api/jobs/{job.id}/")
    body = resp.json()
    assert body["status"] == "done"
    assert body["nextPollMs"] == 5000
    assert all(s["state"] == "done" for s in body["stages"])
    # No related Quote model yet — should be None.
    assert body["quote"] is None


@pytest.mark.django_db
def test_get_job_failed_can_retry_and_error_message():
    job = JobFactory(
        status="failed",
        stage="ai_extraction",
        progress=42,
        error_message="ollama timeout",
    )
    resp = APIClient().get(f"/api/jobs/{job.id}/")
    body = resp.json()
    assert body["status"] == "failed"
    assert body["canRetry"] is True
    assert body["error"]["message"] == "ollama timeout"
    assert body["nextPollMs"] == 5000


@pytest.mark.django_db
def test_get_job_unknown_id_returns_404_envelope():
    resp = APIClient().get("/api/jobs/00000000-0000-0000-0000-000000000000/")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"]


@pytest.mark.django_db
def test_get_job_malformed_uuid_returns_404():
    resp = APIClient().get("/api/jobs/not-a-uuid/")
    assert resp.status_code == 404
