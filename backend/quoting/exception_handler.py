"""Custom DRF exception handler + Django error views.

Goal: every error leaving the backend is a JSON envelope of the shape

    {"error": {"code": "<code>", "message": "<human msg>", "details": <any>}}

never an HTML traceback or Django's default error page.
"""
from __future__ import annotations

import logging
from typing import Any

from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

logger = logging.getLogger(__name__)


def _envelope(code: str, message: str, details: Any = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


# --- DRF hook -----------------------------------------------------------
def api_exception_handler(exc, context):
    """Wrap DRF responses in our envelope; render unhandled errors as JSON 500."""
    response = drf_default_handler(exc, context)

    if response is not None:
        code = exc.__class__.__name__
        if isinstance(exc, exceptions.NotFound):
            code = "not_found"
        elif isinstance(exc, exceptions.PermissionDenied):
            code = "permission_denied"
        elif isinstance(exc, exceptions.NotAuthenticated):
            code = "not_authenticated"
        elif isinstance(exc, exceptions.MethodNotAllowed):
            code = "method_not_allowed"

        message = _stringify_detail(getattr(exc, "detail", None)) or str(exc)
        details = response.data
        response.data = _envelope(code=code, message=message, details=details)
        return response

    # Non-DRF / unhandled — log + 500 envelope.
    logger.exception("Unhandled exception in API view", exc_info=exc)
    return Response(
        _envelope(
            code="server_error",
            message="Internal server error.",
            details=None,
        ),
        status=500,
    )


def _stringify_detail(detail: Any) -> str:
    if detail is None:
        return ""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list) and detail:
        return _stringify_detail(detail[0])
    if isinstance(detail, dict):
        # Pick the first leaf message for a readable summary.
        for value in detail.values():
            text = _stringify_detail(value)
            if text:
                return text
    return str(detail)


# --- Django handler400/404/500 -----------------------------------------
def bad_request(request, exception=None, *args, **kwargs):
    return JsonResponse(
        _envelope("bad_request", "Bad request.", details=str(exception) if exception else None),
        status=400,
    )


def not_found(request, exception=None, *args, **kwargs):
    return JsonResponse(
        _envelope("not_found", "Resource not found.", details=request.path),
        status=404,
    )


def server_error(request, *args, **kwargs):
    return JsonResponse(
        _envelope("server_error", "Internal server error.", details=None),
        status=500,
    )
