"""Views for the quoting app."""
from __future__ import annotations

from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import status as http_status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from quoting.bff import serialize_job_for_ui
from quoting.models import Job
from quoting.serializers import JobCreateSerializer
from quoting.tasks import build_pipeline
from radii.celery import app as celery_app


_CANCELLABLE_STATUSES = {"pending", "processing"}


@api_view(["GET"])
def health(_request):
    """Liveness probe used by docker-compose and load balancers."""
    return Response({"ok": True})


@api_view(["POST"])
def create_job(request):
    """POST /api/jobs/ — validate, persist, enqueue placeholder, return BFF payload."""
    serializer = JobCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    job = serializer.save()

    # REQ-0034: dispatch the real pipeline (parse_geometry -> build_quote).
    # Best-effort enqueue: the response shape is what the frontend consumes,
    # so we don't fail the request if the broker is unavailable.
    try:
        result = build_pipeline(str(job.id)).apply_async()
        # REQ-0061: persist the chain task id so DELETE can revoke it.
        # Reload from DB so we don't clobber payload mutations made by tasks
        # that already ran (eager mode runs them inline before we get here).
        try:
            task_id = getattr(result, "id", None)
            if task_id:
                job.refresh_from_db()
                payload = dict(job.payload or {})
                payload["pipeline_task_id"] = task_id
                job.payload = payload
                job.save(update_fields=["payload", "updated_at"])
        except Exception:  # pragma: no cover - never break the POST on bookkeeping
            pass
    except Exception:  # pragma: no cover - broker errors swallowed
        pass

    return Response(
        serialize_job_for_ui(job),
        status=http_status.HTTP_202_ACCEPTED,
    )


@api_view(["GET", "DELETE"])
def job_detail(request, job_id):
    """GET → poll BFF payload. DELETE → cancel + revoke (REQ-0061)."""
    try:
        job = get_object_or_404(Job, pk=job_id)
    except Http404:
        return Response(
            {
                "error": {
                    "code": "not_found",
                    "message": "Job not found.",
                    "details": request.path,
                }
            },
            status=http_status.HTTP_404_NOT_FOUND,
        )

    if request.method == "DELETE":
        if job.status not in _CANCELLABLE_STATUSES:
            return Response(
                {
                    "error": {
                        "code": "job_not_cancellable",
                        "message": (
                            f"Job in status '{job.status}' cannot be cancelled."
                        ),
                    }
                },
                status=http_status.HTTP_409_CONFLICT,
            )

        # Best-effort revoke; broker may be unavailable (eager mode / POC).
        task_id = (job.payload or {}).get("pipeline_task_id")
        if task_id:
            try:
                celery_app.control.revoke(task_id, terminate=True)
            except Exception:  # pragma: no cover - revoke is best-effort
                pass

        job.mark_cancelled()
        return Response(serialize_job_for_ui(job), status=http_status.HTTP_200_OK)

    return Response(serialize_job_for_ui(job))


# Backwards-compatible alias used by older imports/tests.
get_job = job_detail
