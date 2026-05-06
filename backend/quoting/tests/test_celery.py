"""REQ-0006: celery wiring + eager mode."""
import pytest


def test_celery_app_importable():
    from radii.celery import app as celery_app

    assert celery_app is not None
    # Expose as `from radii import celery_app` too.
    from radii import celery_app as alias

    assert alias is celery_app


def test_task_routes_cover_three_queues():
    from radii.celery import app

    routes = app.conf.task_routes or {}
    queues = {entry["queue"] for entry in routes.values()}
    assert {"cpu_heavy", "io_llm", "quick"}.issubset(queues), queues


def test_eager_add_runs_synchronously(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    from quoting.tasks import add

    result = add.delay(2, 3)
    assert result.get(timeout=2) == 5
