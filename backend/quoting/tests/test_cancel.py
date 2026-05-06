"""Tests for DELETE /api/jobs/{id}/ — cancel + revoke (REQ-0061)."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from quoting.factories import JobFactory


@pytest.mark.django_db
def test_delete_pending_job_cancels_and_returns_bff_payload():
    job = JobFactory(status="pending", stage="queued", progress=0)
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["jobId"] == str(job.id)
    assert body["status"] == "cancelled"
    job.refresh_from_db()
    assert job.status == "cancelled"


@pytest.mark.django_db
def test_delete_processing_job_cancels():
    job = JobFactory(status="processing", stage="parsing", progress=30)
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "cancelled"
    job.refresh_from_db()
    assert job.status == "cancelled"


@pytest.mark.django_db
def test_delete_done_job_returns_409_envelope():
    job = JobFactory(status="done", stage="finished", progress=100)
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "job_not_cancellable"
    assert body["error"]["message"]
    job.refresh_from_db()
    assert job.status == "done"


@pytest.mark.django_db
def test_delete_failed_job_returns_409_envelope():
    job = JobFactory(status="failed", stage="parsing", progress=10)
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "job_not_cancellable"


@pytest.mark.django_db
def test_delete_already_cancelled_job_returns_409_envelope():
    job = JobFactory(status="cancelled", stage="queued", progress=0)
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 409
    body = resp.json()
    assert body["error"]["code"] == "job_not_cancellable"


@pytest.mark.django_db
def test_delete_unknown_job_returns_404_envelope():
    resp = APIClient().delete("/api/jobs/00000000-0000-0000-0000-000000000000/")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"]


@pytest.mark.django_db
def test_delete_calls_celery_revoke_with_task_id():
    job = JobFactory(
        status="processing",
        stage="parsing",
        progress=30,
        payload={"pipeline_task_id": "task-abc-123"},
    )
    with patch("quoting.views.celery_app") as celery_mock:
        resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    celery_mock.control.revoke.assert_called_once_with(
        "task-abc-123", terminate=True
    )
    job.refresh_from_db()
    assert job.status == "cancelled"


@pytest.mark.django_db
def test_delete_without_task_id_does_not_break():
    job = JobFactory(status="pending", stage="queued", progress=0, payload={})
    resp = APIClient().delete(f"/api/jobs/{job.id}/")
    assert resp.status_code == 200
    job.refresh_from_db()
    assert job.status == "cancelled"


@pytest.mark.django_db
def test_cancelled_status_in_bff_progress_label():
    job = JobFactory(status="cancelled", stage="parsing", progress=30)
    from quoting.bff import serialize_job_for_ui
    payload = serialize_job_for_ui(job)
    assert payload["status"] == "cancelled"
    assert payload["progressLabel"] == "Cancelado"
    assert payload["canRetry"] is False
