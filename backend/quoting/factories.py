"""factory_boy factories for the quoting app."""
from __future__ import annotations

import factory

from quoting.models import Job


class JobFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Job

    status = "pending"
    stage = "queued"
    progress = 0
    payload = factory.LazyFunction(dict)
    error_message = ""
