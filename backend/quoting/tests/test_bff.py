"""Tests for quoting.bff.serialize_job_for_ui — pure function, no HTTP."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from quoting.bff import serialize_job_for_ui


def _job(**kwargs):
    """Build a stand-in Job-like object. The serializer must use only attributes
    so we don't have to hit the DB."""
    base = dict(
        id="11111111-1111-1111-1111-111111111111",
        status="pending",
        stage="queued",
        progress=0,
        error_message="",
    )
    base.update(kwargs)
    return SimpleNamespace(**base)


# ---------- Basic shape ----------------------------------------------------


def test_pending_queued_job_shape():
    payload = serialize_job_for_ui(_job())
    assert payload["jobId"] == "11111111-1111-1111-1111-111111111111"
    assert payload["status"] == "pending"
    assert payload["stage"] == "queued"
    assert payload["progressPct"] == 0
    assert payload["progressLabel"] == "En cola"
    assert payload["nextPollMs"] == 1000
    assert payload["canRetry"] is False
    assert payload["quote"] is None
    assert payload["extraction"] is None
    assert payload["error"] is None


def test_stages_array_always_three_items_in_order():
    payload = serialize_job_for_ui(_job())
    assert [s["key"] for s in payload["stages"]] == [
        "parsing",
        "ai_extraction",
        "quoting",
    ]
    assert [s["label"] for s in payload["stages"]] == [
        "Procesando geometría",
        "Extrayendo requerimientos con IA",
        "Calculando cotización",
    ]
    for s in payload["stages"]:
        assert s["state"] in {"pending", "active", "done", "failed"}


# ---------- Stage / status mapping ----------------------------------------


def test_pending_status_all_stages_pending():
    payload = serialize_job_for_ui(_job(status="pending", stage="queued"))
    assert [s["state"] for s in payload["stages"]] == [
        "pending",
        "pending",
        "pending",
    ]


def test_processing_parsing_marks_first_active():
    payload = serialize_job_for_ui(
        _job(status="processing", stage="parsing", progress=60)
    )
    assert payload["status"] == "processing"
    assert payload["progressPct"] == 60
    assert payload["progressLabel"] == "Procesando geometría"
    assert payload["nextPollMs"] == 500
    assert [s["state"] for s in payload["stages"]] == [
        "active",
        "pending",
        "pending",
    ]


def test_processing_ai_extraction_marks_second_active_first_done():
    payload = serialize_job_for_ui(
        _job(status="processing", stage="ai_extraction", progress=40)
    )
    assert payload["progressLabel"] == "Extrayendo requerimientos con IA"
    assert [s["state"] for s in payload["stages"]] == [
        "done",
        "active",
        "pending",
    ]


def test_processing_quoting_marks_third_active():
    payload = serialize_job_for_ui(
        _job(status="processing", stage="quoting", progress=80)
    )
    assert payload["progressLabel"] == "Calculando cotización"
    assert [s["state"] for s in payload["stages"]] == [
        "done",
        "done",
        "active",
    ]


def test_done_marks_all_stages_done():
    payload = serialize_job_for_ui(
        _job(status="done", stage="finished", progress=100)
    )
    assert payload["status"] == "done"
    assert payload["progressLabel"] == "Listo"
    assert payload["nextPollMs"] == 5000
    assert payload["canRetry"] is False
    assert [s["state"] for s in payload["stages"]] == ["done", "done", "done"]


def test_failed_at_ai_extraction_marks_failed_correctly():
    job = _job(
        status="failed",
        stage="ai_extraction",
        progress=42,
        error_message="model timeout",
    )
    payload = serialize_job_for_ui(job)
    assert payload["status"] == "failed"
    assert payload["canRetry"] is True
    assert payload["nextPollMs"] == 5000
    assert payload["error"] == {"code": "job_failed", "message": "model timeout"}
    assert [s["state"] for s in payload["stages"]] == [
        "done",
        "failed",
        "pending",
    ]


def test_failed_without_message_uses_default():
    payload = serialize_job_for_ui(
        _job(status="failed", stage="parsing", error_message="")
    )
    assert payload["error"]["code"] == "job_failed"
    assert payload["error"]["message"]  # non-empty default


# ---------- Quote / Extraction --------------------------------------------


def test_quote_block_when_present():
    quote = SimpleNamespace(
        total_price="1234.56",
        currency="USD",
        lead_time_days=7,
        breakdown_lines=["Material: $400", "Labor: $834.56"],
    )
    job = _job(status="done", stage="finished", progress=100)
    job.quote = quote
    payload = serialize_job_for_ui(job)
    assert payload["quote"] == {
        "totalPrice": "$1,234.56 USD",
        "currency": "USD",
        "leadTimeDays": 7,
        "breakdownLines": ["Material: $400", "Labor: $834.56"],
    }


def test_extraction_block_when_present():
    extraction = SimpleNamespace(
        status="ok",
        material="aluminio 6061",
        tolerance_mm=0.1,
        finish="anodizado",
        deadline="2026-06-01",
        urgency="alta",
    )
    job = _job(status="processing", stage="quoting", progress=70)
    job.extraction = extraction
    payload = serialize_job_for_ui(job)
    assert payload["extraction"] == {
        "status": "ok",
        "material": "aluminio 6061",
        "toleranceMm": 0.1,
        "finish": "anodizado",
        "deadline": "2026-06-01",
        "urgency": "alta",
    }


def test_extraction_unavailable_with_nones():
    extraction = SimpleNamespace(
        status="unavailable",
        material=None,
        tolerance_mm=None,
        finish=None,
        deadline=None,
        urgency=None,
    )
    job = _job(status="processing", stage="quoting")
    job.extraction = extraction
    payload = serialize_job_for_ui(job)
    assert payload["extraction"]["status"] == "unavailable"
    assert payload["extraction"]["material"] is None
    assert payload["extraction"]["toleranceMm"] is None


def test_no_drf_import_in_bff():
    """The BFF module must remain pure — no DRF coupling."""
    import quoting.bff as bff_module

    src = open(bff_module.__file__).read()
    assert "rest_framework" not in src
