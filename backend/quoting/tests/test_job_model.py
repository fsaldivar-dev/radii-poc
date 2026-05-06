"""Tests for the Job model (REQ-0010)."""
from __future__ import annotations

import uuid

import pytest

from quoting.factories import JobFactory
from quoting.models import Job


pytestmark = pytest.mark.django_db


def test_factory_defaults():
    job = JobFactory()
    assert isinstance(job.id, uuid.UUID)
    assert job.status == "pending"
    assert job.stage == "queued"
    assert job.progress == 0
    assert job.error_message == ""
    assert job.created_at is not None
    assert job.updated_at is not None


def test_mark_processing():
    job = JobFactory()
    job.mark_processing()
    job.refresh_from_db()
    assert job.status == "processing"


def test_mark_done():
    job = JobFactory(status="processing", progress=50, stage="quoting")
    job.mark_done()
    job.refresh_from_db()
    assert job.status == "done"
    assert job.progress == 100
    assert job.stage == "finished"


def test_mark_failed():
    job = JobFactory(status="processing")
    job.mark_failed("boom")
    job.refresh_from_db()
    assert job.status == "failed"
    assert job.error_message == "boom"


def test_update_stage():
    job = JobFactory()
    job.update_stage("parsing", 30)
    job.refresh_from_db()
    assert job.stage == "parsing"
    assert job.progress == 30


def test_progress_validator_rejects_out_of_range():
    from django.core.exceptions import ValidationError

    job = JobFactory.build(progress=150)
    with pytest.raises(ValidationError):
        job.full_clean()


def test_status_choices_include_all_states():
    statuses = {c[0] for c in Job.STATUS}
    assert statuses == {"pending", "processing", "done", "failed", "cancelled"}


def test_stage_choices_include_all_stages():
    stages = {c[0] for c in Job.STAGES}
    assert stages == {"queued", "parsing", "ai_extraction", "quoting", "finished"}
