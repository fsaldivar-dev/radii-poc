"""URL routes for the quoting API."""
from django.urls import path

from quoting.views import create_job, job_detail

urlpatterns = [
    path("jobs/", create_job, name="jobs-create"),
    path("jobs/<uuid:job_id>/", job_detail, name="jobs-detail"),
]
