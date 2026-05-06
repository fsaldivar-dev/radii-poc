"""Backend-for-Frontend serializer.

Pure functions that translate a `Job` (and its optional related `Quote` /
`Extraction`) into the exact dict shape the frontend expects. No DRF imports
on purpose so this stays trivial to unit-test.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any


# Stage ordering shown to the user (queued/finished are not rendered as steps).
_STAGE_ORDER = ("parsing", "ai_extraction", "quoting")

_STAGE_LABELS = {
    "parsing": "Procesando geometría",
    "ai_extraction": "Extrayendo requerimientos con IA",
    "quoting": "Calculando cotización",
}

_PROGRESS_LABELS = {
    "queued": "En cola",
    "parsing": "Procesando geometría",
    "ai_extraction": "Extrayendo requerimientos con IA",
    "quoting": "Calculando cotización",
    "finished": "Listo",
}


def _next_poll_ms(status: str) -> int:
    if status == "processing":
        return 500
    if status == "pending":
        return 1000
    return 5000  # done | failed | anything else


def _stage_index(stage: str) -> int:
    """Index of the current stage within _STAGE_ORDER, or -1 if pre/post."""
    if stage in _STAGE_ORDER:
        return _STAGE_ORDER.index(stage)
    if stage == "queued":
        return -1
    if stage == "finished":
        return len(_STAGE_ORDER)
    return -1


def _stages_block(status: str, stage: str) -> list[dict[str, str]]:
    idx = _stage_index(stage)
    out: list[dict[str, str]] = []
    for i, key in enumerate(_STAGE_ORDER):
        if status == "done":
            state = "done"
        elif status == "pending":
            state = "pending"
        elif status == "cancelled":
            if i < idx:
                state = "done"
            elif i == idx:
                state = "cancelled"
            else:
                state = "pending"
        elif status == "failed":
            if i < idx:
                state = "done"
            elif i == idx:
                state = "failed"
            else:
                state = "pending"
        else:  # processing (or unknown — treat as processing)
            if i < idx:
                state = "done"
            elif i == idx:
                state = "active"
            else:
                state = "pending"
        out.append({"key": key, "label": _STAGE_LABELS[key], "state": state})
    return out


def _format_total_price(raw: Any, currency: str) -> str:
    """Format a numeric-ish total as ``"$1,234.56 USD"``."""
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        return f"{raw} {currency}".strip()
    return f"${amount:,.2f} {currency}".strip()


def _serialize_quote(quote: Any) -> dict[str, Any] | None:
    if quote is None:
        return None
    currency = getattr(quote, "currency", "USD") or "USD"
    return {
        "totalPrice": _format_total_price(getattr(quote, "total_price", "0"), currency),
        "currency": currency,
        "leadTimeDays": getattr(quote, "lead_time_days", None),
        "breakdownLines": list(getattr(quote, "breakdown_lines", []) or []),
    }


def _serialize_extraction(extraction: Any) -> dict[str, Any] | None:
    if extraction is None:
        return None
    deadline = getattr(extraction, "deadline", None)
    if deadline is not None and not isinstance(deadline, str):
        # date / datetime → ISO string
        deadline = deadline.isoformat()
    return {
        "status": getattr(extraction, "status", "unavailable"),
        "material": getattr(extraction, "material", None),
        "toleranceMm": getattr(extraction, "tolerance_mm", None),
        "finish": getattr(extraction, "finish", None),
        "deadline": deadline,
        "urgency": getattr(extraction, "urgency", None),
    }


def _serialize_error(job: Any) -> dict[str, str] | None:
    if getattr(job, "status", None) != "failed":
        return None
    msg = getattr(job, "error_message", "") or "Job failed."
    return {"code": "job_failed", "message": msg}


def _serialize_silhouette(job: Any) -> dict[str, Any] | None:
    payload = getattr(job, "payload", None)
    if not payload or not isinstance(payload, dict):
        return None
    geo = payload.get("geometria_2d") or {}
    if not isinstance(geo, dict):
        return None
    points = geo.get("puntos_silueta") or []
    style = geo.get("estilo_visual") or {}
    if not points:
        return None
    return {"points": points, "style": style}


def serialize_job_for_ui(job: Any) -> dict[str, Any]:
    """Translate a `Job` (+ optional related quote/extraction) into the BFF dict."""
    status = getattr(job, "status", "pending")
    stage = getattr(job, "stage", "queued")
    progress = int(getattr(job, "progress", 0) or 0)

    progress_label = (
        "Cancelado" if status == "cancelled" else _PROGRESS_LABELS.get(stage, "")
    )

    return {
        "jobId": str(getattr(job, "id", "")),
        "status": status,
        "stage": stage,
        "progressPct": progress,
        "progressLabel": progress_label,
        "stages": _stages_block(status, stage),
        "nextPollMs": _next_poll_ms(status),
        "canRetry": status == "failed",
        "quote": _serialize_quote(getattr(job, "quote", None)),
        "extraction": _serialize_extraction(getattr(job, "extraction", None)),
        "error": _serialize_error(job),
        "silhouette": _serialize_silhouette(job),
    }
