"""Tests for POST /api/jobs/ — creates Job and returns BFF payload."""
from __future__ import annotations

import json
import time
from unittest import mock

import pytest
from rest_framework.test import APIClient

from quoting.models import Job


VALID_PAYLOAD = {
    "geometria_2d": {
        "puntos_silueta": [
            {"x": 0.0, "y": 0.0},
            {"x": 10.0, "y": 0.0},
            {"x": 10.0, "y": 5.0},
            {"x": 0.0, "y": 5.0},
        ]
    }
}


@pytest.mark.django_db
def test_post_jobs_valid_returns_202_with_bff_shape():
    client = APIClient()
    with mock.patch("quoting.views.build_pipeline") as build_pipeline:
        build_pipeline.return_value.apply_async.return_value = None
        add_delay = build_pipeline  # alias used below
        resp = client.post(
            "/api/jobs/",
            data=json.dumps({"payload": VALID_PAYLOAD}),
            content_type="application/json",
        )
    assert resp.status_code == 202, resp.content
    body = resp.json()
    # BFF shape:
    assert set(body.keys()) >= {
        "jobId",
        "status",
        "stage",
        "progressPct",
        "progressLabel",
        "stages",
        "nextPollMs",
        "canRetry",
        "quote",
        "extraction",
        "error",
    }
    assert body["status"] == "pending"
    assert body["stage"] == "queued"
    assert body["progressPct"] == 0
    assert body["nextPollMs"] == 1000
    assert body["canRetry"] is False
    assert body["quote"] is None
    assert body["error"] is None
    assert len(body["stages"]) == 3
    # Job persisted
    assert Job.objects.filter(id=body["jobId"]).exists()
    # Placeholder task enqueued
    assert add_delay.called


@pytest.mark.django_db
def test_post_jobs_accepts_flat_body():
    client = APIClient()
    with mock.patch("quoting.views.build_pipeline") as _bp:
        _bp.return_value.apply_async.return_value = None
        resp = client.post(
            "/api/jobs/",
            data=json.dumps(VALID_PAYLOAD),
            content_type="application/json",
        )
    assert resp.status_code == 202, resp.content


@pytest.mark.django_db
def test_post_jobs_invalid_returns_400_envelope():
    client = APIClient()
    bad = {"payload": {"geometria_2d": {"puntos_silueta": [{"x": 0, "y": 0}]}}}
    resp = client.post(
        "/api/jobs/",
        data=json.dumps(bad),
        content_type="application/json",
    )
    assert resp.status_code == 400
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"]
    assert body["error"]["message"]


@pytest.mark.django_db
def test_post_jobs_missing_body_returns_400_envelope():
    client = APIClient()
    resp = client.post(
        "/api/jobs/",
        data=json.dumps({}),
        content_type="application/json",
    )
    assert resp.status_code == 400
    body = resp.json()
    assert "error" in body


@pytest.mark.django_db
def test_post_jobs_response_under_200ms():
    client = APIClient()
    with mock.patch("quoting.views.build_pipeline") as _bp:
        _bp.return_value.apply_async.return_value = None
        # Warm up (cold start excluded).
        client.post(
            "/api/jobs/",
            data=json.dumps({"payload": VALID_PAYLOAD}),
            content_type="application/json",
        )
        t0 = time.perf_counter()
        resp = client.post(
            "/api/jobs/",
            data=json.dumps({"payload": VALID_PAYLOAD}),
            content_type="application/json",
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
    assert resp.status_code == 202
    assert elapsed_ms < 200, f"too slow: {elapsed_ms:.1f}ms"
