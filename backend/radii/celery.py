"""Celery application for radii.

Importable as `radii.celery.app` and `from radii import celery_app`.
Three queues: cpu_heavy, io_llm, quick.
"""
from __future__ import annotations

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "radii.settings")

app = Celery("radii")

# Pull every CELERY_* setting from Django settings.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Discover tasks.py inside every installed app.
app.autodiscover_tasks()


@app.task(bind=True, name="radii.debug_task")
def debug_task(self) -> str:  # pragma: no cover - smoke task only.
    return f"request: {self.request!r}"
