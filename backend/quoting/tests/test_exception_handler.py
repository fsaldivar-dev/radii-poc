"""REQ-0005: every error response is JSON with a stable envelope."""
import json

import pytest
from django.test import override_settings
from django.urls import path
from rest_framework import serializers, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.test import APIClient

from quoting.exception_handler import api_exception_handler  # noqa: F401


# --- ad-hoc views to drive errors --------------------------------------
class _ToyInput(serializers.Serializer):
    value = serializers.IntegerField()


@api_view(["POST"])
def _validation_view(request):
    serializer = _ToyInput(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response({"ok": True})


@api_view(["GET"])
def _boom_view(_request):
    raise RuntimeError("kaboom")


_extra_urlpatterns = [
    path("api/_test/validate/", _validation_view),
    path("api/_test/boom/", _boom_view),
]


@pytest.fixture
def urlconf(tmp_path, settings):
    """Build a test-only URLconf that includes the real one + ad-hoc views."""
    from radii import urls as root_urls

    module_name = "quoting.tests._inline_urls"
    import sys
    import types

    module = types.ModuleType(module_name)
    module.urlpatterns = list(root_urls.urlpatterns) + _extra_urlpatterns
    module.handler400 = root_urls.handler400
    module.handler404 = root_urls.handler404
    module.handler500 = root_urls.handler500
    sys.modules[module_name] = module

    settings.ROOT_URLCONF = module_name
    yield module_name


# --- tests --------------------------------------------------------------

def test_validation_error_returns_envelope(urlconf):
    client = APIClient()
    response = client.post(
        "/api/_test/validate/", data={"value": "not-a-number"}, format="json"
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    body = response.json()
    assert "error" in body, body
    assert body["error"]["code"] == "ValidationError"
    assert "message" in body["error"]
    assert "details" in body["error"]


def test_404_returns_json_envelope(urlconf):
    client = APIClient()
    response = client.get("/api/no-existe/")
    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/json")
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert "message" in body["error"]


def test_unhandled_exception_returns_json_500(urlconf, settings):
    settings.DEBUG = False
    client = APIClient(raise_request_exception=False)
    response = client.get("/api/_test/boom/")
    assert response.status_code == 500
    assert response["Content-Type"].startswith("application/json")
    body = response.json()
    assert body["error"]["code"] in ("server_error", "internal_error")
    assert "message" in body["error"]
