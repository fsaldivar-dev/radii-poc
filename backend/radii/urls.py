"""Root URLconf for radii."""
from django.urls import include, path

from quoting.views import health

# JSON error handlers (see quoting.exception_handler).
handler400 = "quoting.exception_handler.bad_request"
handler404 = "quoting.exception_handler.not_found"
handler500 = "quoting.exception_handler.server_error"

urlpatterns = [
    path("health/", health, name="health"),
    path("api/", include("quoting.urls")),
]
