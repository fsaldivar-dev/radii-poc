"""Celery tasks for the quoting app.

The `add` task is a placeholder used to validate Celery wiring (REQ-0006).
`parse_geometry` (REQ-0031) computes geometric metrics from the input payload.
`extract_with_ollama` (REQ-0041) calls the Ollama client and persists an
`Extraction` row tied to the Job.
`build_quote` (REQ-0033) calls the deterministic pricing service and persists
a `Quote` row.
`build_pipeline` (REQ-0034) returns a celery chain wiring the steps together.
"""
from __future__ import annotations

import logging
from decimal import Decimal

from celery import chain, shared_task

from quoting.services import geometry, ollama_client, pricing


logger = logging.getLogger(__name__)


# --- REQ-0031: parse_geometry -----------------------------------------------


@shared_task(name="quoting.tasks.parse_geometry")
def parse_geometry(job_id: str) -> str:
    """Compute geometric metrics for a Job and persist them under payload["metrics"].

    - Routed to `cpu_heavy` queue via the `parse_*` prefix.
    - Updates stage to "parsing" with progress 0 -> 60 around the work.
    - On failure marks the job as failed and returns "failed" (no re-raise),
      so a downstream chained task can short-circuit by checking job state.
    """
    from quoting.models import Job

    try:
        job = Job.objects.get(pk=job_id)
    except Job.DoesNotExist:
        logger.error("parse_geometry: job %s not found", job_id)
        return "failed"

    job.update_stage("parsing", 0)

    try:
        payload = job.payload or {}
        geom = payload.get("geometria_2d")
        if not isinstance(geom, dict):
            raise ValueError("payload missing geometria_2d block")

        puntos = geom.get("puntos_silueta")
        if not isinstance(puntos, list) or len(puntos) < 3:
            raise ValueError("geometria_2d.puntos_silueta missing or too short")

        # Update mid-progress so observers see motion.
        job.update_stage("parsing", 30)

        bbox = geometry.bounding_box(puntos)
        metrics = {
            "area": geometry.polygon_area(puntos),
            "perimeter": geometry.perimeter(puntos),
            "bbox": bbox,
            "segments_count": len(puntos),
            "segments_by_type": geometry.count_segments(puntos),
            "thread": geometry.detect_thread(geom.get("patron_rosca")),
        }

        job.payload = {**payload, "metrics": metrics}
        job.save(update_fields=["payload", "updated_at"])
        job.update_stage("parsing", 60)
        return "ok"
    except Exception as exc:  # noqa: BLE001 - we *want* to swallow
        logger.exception("parse_geometry failed for job %s", job_id)
        job.mark_failed(f"parse_geometry: {exc}")
        return "failed"


@shared_task(name="quoting.tasks.add")
def add(x: int, y: int) -> int:
    """Trivial task to verify broker/result wiring + eager mode."""
    return x + y


_EXTRACTION_FIELDS = ("material", "tolerance_mm", "finish", "deadline", "urgency")


@shared_task(name="quoting.tasks.extract_with_ollama")
def extract_with_ollama(job_id: str) -> str:
    """Run Ollama extraction for a Job and persist the result.

    - Routed to `io_llm` queue via CELERY_TASK_ROUTES (`extract_*` prefix).
    - Bumps job progress 60 -> 90 around the call.
    - Never marks the job as failed; LLM errors degrade to `status="unavailable"`.
    - Empty/missing `notas_cliente` -> `status="skipped"`.
    """
    # Local import to avoid AppRegistry issues at module import time.
    from quoting.models import Extraction, Job

    job = Job.objects.get(pk=job_id)

    # If a previous step already marked failed, do nothing further.
    if job.status == "failed":
        logger.info("extract_with_ollama: skipping job %s (already failed)", job_id)
        return "skipped"

    job.update_stage("ai_extraction", 60)

    notas = (job.payload or {}).get("notas_cliente")

    if not notas:
        Extraction.objects.create(job=job, status="skipped")
        job.update_stage("ai_extraction", 90)
        return "skipped"

    try:
        data = ollama_client.extract_requirements(notas)
    except (
        ollama_client.OllamaTimeout,
        ollama_client.OllamaUnavailable,
        ollama_client.OllamaInvalidResponse,
    ) as exc:
        logger.warning("Ollama extraction failed for job %s: %s", job_id, exc)
        Extraction.objects.create(
            job=job,
            status="unavailable",
            error_message=str(exc),
        )
        job.update_stage("ai_extraction", 90)
        return "unavailable"

    fields = {k: data.get(k) for k in _EXTRACTION_FIELDS}
    Extraction.objects.create(
        job=job,
        status="ok",
        raw_response=data,
        **fields,
    )
    job.update_stage("ai_extraction", 90)
    return "ok"


# --- REQ-0033: build_quote --------------------------------------------------


def _extraction_to_pricing_dict(extraction) -> dict | None:
    if extraction is None:
        return None
    return {
        "material": extraction.material,
        "tolerance_mm": extraction.tolerance_mm,
        "finish": extraction.finish,
        "deadline": extraction.deadline.isoformat() if extraction.deadline else None,
        "urgency": extraction.urgency,
    }


@shared_task(name="quoting.tasks.quote_build")
def build_quote(job_id: str) -> str:
    """Compute and persist a Quote row from the metrics in job.payload.

    - Routed to `quick` via the `quote_*` prefix.
    - Reads `job.payload["metrics"]`. If missing -> mark failed, return "failed".
    - Marks job done at the end (stage "finished", progress 100).
    """
    from quoting.models import Job, Quote

    try:
        job = Job.objects.get(pk=job_id)
    except Job.DoesNotExist:
        logger.error("build_quote: job %s not found", job_id)
        return "failed"

    # If a previous step already marked failed, do nothing further.
    if job.status == "failed":
        logger.info("build_quote: skipping job %s (already failed)", job_id)
        return "skipped"

    metrics = (job.payload or {}).get("metrics")
    if not metrics:
        job.mark_failed("missing metrics")
        return "failed"

    job.update_stage("quoting", 95)

    try:
        extraction = getattr(job, "extraction", None)
        extraction_dict = _extraction_to_pricing_dict(extraction)
        result = pricing.compute_quote(metrics, extraction=extraction_dict)

        total = Decimal(str(result["total"]))
        Quote.objects.create(
            job=job,
            unit_price=total,            # POC: qty assumed 1
            total_price=total,
            currency=result.get("currency", "USD"),
            breakdown=result,            # full pricing dict (incl. breakdown_lines)
            lead_time_days=int(result.get("lead_time_days", 0)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("build_quote failed for job %s", job_id)
        job.mark_failed(f"build_quote: {exc}")
        return "failed"

    job.update_stage("quoting", 100)
    job.mark_done()
    return "ok"


# --- REQ-0034: pipeline -----------------------------------------------------


def build_pipeline(job_id: str):
    """Return the celery chain for the quoting pipeline.

    Currently: parse_geometry -> build_quote.
    The Ollama extraction step (REQ-0042) will be inserted here later.
    Uses ``.si(...)`` (immutable signature) for build_quote so the result
    of parse_geometry is *not* injected as an arg.
    """
    return chain(
        parse_geometry.si(str(job_id)),
        extract_with_ollama.si(str(job_id)),
        build_quote.si(str(job_id)),
    )
