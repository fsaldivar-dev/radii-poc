"""REQ-0033: Quote model + build_quote task."""
from __future__ import annotations

from decimal import Decimal

import pytest

from quoting.factories import JobFactory
from quoting.models import Job, Quote
from quoting.tasks import build_quote


pytestmark = pytest.mark.django_db


METRICS_OK = {
    "area": 50.0,
    "perimeter": 30.0,
    "bbox": {"min_x": 0.0, "min_y": 0.0, "max_x": 10.0, "max_y": 5.0,
             "width": 10.0, "height": 5.0},
    "segments_count": 4,
    "thread": {"has_thread": False, "density": 0.0},
}


def test_build_quote_routed_to_quick():
    from django.conf import settings

    routes = settings.CELERY_TASK_ROUTES
    assert routes["quoting.tasks.quote_*"]["queue"] == "quick"


def test_build_quote_creates_quote_with_total_gt_zero():
    job = JobFactory(payload={"metrics": METRICS_OK}, stage="ai_extraction", progress=90)
    build_quote(str(job.id))

    job.refresh_from_db()
    assert hasattr(job, "quote") and job.quote is not None
    quote: Quote = job.quote
    assert quote.total_price > Decimal("0")
    assert quote.unit_price == quote.total_price  # POC qty=1
    assert quote.currency == "USD"
    assert quote.lead_time_days >= 3
    assert isinstance(quote.breakdown, dict)
    assert quote.breakdown.get("breakdown_lines")


def test_build_quote_marks_done_and_progress_100():
    job = JobFactory(payload={"metrics": METRICS_OK}, stage="ai_extraction", progress=90)
    build_quote(str(job.id))

    job.refresh_from_db()
    assert job.status == "done"
    assert job.stage == "finished"
    assert job.progress == 100


def test_build_quote_missing_metrics_marks_failed():
    job = JobFactory(payload={})
    build_quote(str(job.id))

    job.refresh_from_db()
    assert job.status == "failed"
    assert "metric" in job.error_message.lower()
    assert not Quote.objects.filter(job=job).exists()


def test_build_quote_one_to_one_related_name():
    job = JobFactory(payload={"metrics": METRICS_OK})
    build_quote(str(job.id))

    job.refresh_from_db()
    # related_name="quote"
    assert job.quote.total_price > Decimal("0")
    assert Quote.objects.filter(job=job).count() == 1


def test_build_quote_uses_extraction_when_present():
    """If a related Extraction exists, pricing should consider it."""
    from quoting.models import Extraction

    job = JobFactory(payload={"metrics": METRICS_OK})
    Extraction.objects.create(
        job=job,
        status="ok",
        material="aluminum_6061",
        tolerance_mm=0.05,
        finish="anodized",
        urgency="high",
    )
    build_quote(str(job.id))

    job.refresh_from_db()
    # high urgency + tight tol + thread? -> lead time bumped
    assert job.quote.lead_time_days >= 5


def test_build_quote_eager_via_delay(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    job = JobFactory(payload={"metrics": METRICS_OK})
    build_quote.delay(str(job.id)).get(timeout=2)

    job.refresh_from_db()
    assert job.status == "done"
    assert job.quote.total_price > Decimal("0")
