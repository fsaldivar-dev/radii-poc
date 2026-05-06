"""Locust load test suite for Radii POC (REQ-0051).

Scenarios: SmallUser (n=100), MediumUser (n=10_000), LargeUser (n=100_000).
Each user:
    1. Generates a synthetic JSON payload (via
       ``quoting.tests.fixtures.json_generator.generate``).
    2. POSTs to ``/api/jobs/`` and captures ``jobId``.
    3. Polls ``GET /api/jobs/{id}/`` every 1s until ``estado == done``
       (or ``error``) or a 60s timeout elapses.
    4. Records a custom ``end_to_end`` request event with the total
       wall-clock time of the pipeline (parse -> extract -> quote).

Run (docker-compose, perf profile):
    docker compose --profile perf up locust

Run (headless, CI-friendly):
    locust -f backend/locust/locustfile.py --headless \\
        -u 50 -r 5 -t 2m \\
        --html report.html \\
        --host http://web:8000

Inside the locust container the backend code is importable because the
compose file mounts ``./backend`` under ``/mnt/locust/backend`` (see
``docker-compose.yml``). When running standalone, ensure ``backend/`` is
on ``PYTHONPATH``; otherwise the module falls back to an inline minimal
generator so the file remains executable.
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
from typing import Any

from locust import HttpUser, between, events, task

# --------------------------------------------------------------------------- #
# Payload generation                                                          #
# --------------------------------------------------------------------------- #
# Make the backend package importable when running locust standalone.
_HERE = os.path.dirname(os.path.abspath(__file__))
for candidate in (
    os.path.join(_HERE, ".."),                 # ../backend (when in backend/locust)
    os.path.join(_HERE, "..", ".."),           # repo root (when mounted at /mnt/locust)
    os.path.join(_HERE, "..", "..", "backend"),
    "/app",                                    # backend container path
    "/mnt/locust/backend",                     # docker-compose mount
):
    abs_path = os.path.abspath(candidate)
    if abs_path not in sys.path and os.path.isdir(abs_path):
        sys.path.insert(0, abs_path)

try:
    from quoting.tests.fixtures.json_generator import generate as _generate
except Exception:  # pragma: no cover - fallback when backend not importable
    def _generate(n: int = 100, seed: int | None = None) -> dict[str, Any]:
        rng = random.Random(seed)
        # Minimal closed polygon; not realistic but valid shape for load.
        pts = [
            {"x": float(i), "y": float((i * 7) % 13)} for i in range(max(3, n) - 1)
        ]
        pts.append({"x": pts[0]["x"], "y": pts[0]["y"]})
        return {
            "geometria_2d": {
                "unidad": "mm",
                "puntos_silueta": pts,
                "estilo_visual": "tornillo",
                "patron_rosca": "metrico",
            },
            "notas_cliente": rng.choice(["urgente", "estandar", "calidad alta"]),
        }


# --------------------------------------------------------------------------- #
# Tunables                                                                    #
# --------------------------------------------------------------------------- #
POLL_INTERVAL_S = float(os.environ.get("RADII_POLL_INTERVAL", "1.0"))
POLL_TIMEOUT_S = float(os.environ.get("RADII_POLL_TIMEOUT", "60.0"))
TERMINAL_STATES = {"done", "error", "failed", "completed"}


# --------------------------------------------------------------------------- #
# Custom metric: end-to-end pipeline time                                     #
# --------------------------------------------------------------------------- #
@events.request.add_listener
def _on_request(name, response_time, exception, **_kwargs):
    # Hook reserved for sinks (Prometheus, CSV, etc.). Locust already
    # aggregates per-name p50/p95/p99 — we just want the listener wired
    # so custom events under names "e2e:*" surface in the report.
    return None


def _fire_e2e(*, name: str, start: float, success: bool, exc: Exception | None = None) -> None:
    """Emit a synthetic request event so end-to-end shows up in stats."""
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    events.request.fire(
        request_type="E2E",
        name=name,
        response_time=elapsed_ms,
        response_length=0,
        exception=exc if not success else None,
        context={},
    )


# --------------------------------------------------------------------------- #
# Shared behaviour                                                            #
# --------------------------------------------------------------------------- #
class _RadiiUserBase(HttpUser):
    """Base class — concrete subclasses set ``N_POINTS`` and ``weight``."""

    abstract = True
    wait_time = between(1, 3)
    N_POINTS: int = 100
    SCENARIO_LABEL: str = "small"

    def _post_job(self) -> str | None:
        payload = _generate(n=self.N_POINTS)
        body = json.dumps(payload)
        with self.client.post(
            "/api/jobs/",
            data=body,
            headers={"Content-Type": "application/json"},
            name=f"POST /api/jobs/ [{self.SCENARIO_LABEL}]",
            catch_response=True,
        ) as resp:
            if resp.status_code not in (200, 201, 202):
                resp.failure(f"unexpected status {resp.status_code}")
                return None
            try:
                data = resp.json()
            except Exception as exc:
                resp.failure(f"non-json body: {exc}")
                return None
            job_id = data.get("jobId") or data.get("id")
            if not job_id:
                resp.failure("missing jobId in response")
                return None
            resp.success()
            return str(job_id)

    def _poll_until_done(self, job_id: str) -> bool:
        deadline = time.perf_counter() + POLL_TIMEOUT_S
        url = f"/api/jobs/{job_id}/"
        poll_name = f"GET /api/jobs/[id] [{self.SCENARIO_LABEL}]"
        while time.perf_counter() < deadline:
            with self.client.get(url, name=poll_name, catch_response=True) as resp:
                if resp.status_code != 200:
                    resp.failure(f"unexpected status {resp.status_code}")
                    return False
                try:
                    data = resp.json()
                except Exception as exc:
                    resp.failure(f"non-json body: {exc}")
                    return False
                resp.success()
                estado = (data.get("estado") or data.get("status") or "").lower()
                if estado in TERMINAL_STATES:
                    return estado in {"done", "completed"}
            time.sleep(POLL_INTERVAL_S)
        return False

    @task
    def upload_and_poll(self) -> None:
        start = time.perf_counter()
        job_id = self._post_job()
        if not job_id:
            _fire_e2e(
                name=f"e2e [{self.SCENARIO_LABEL}]",
                start=start,
                success=False,
                exc=RuntimeError("post failed"),
            )
            return
        ok = self._poll_until_done(job_id)
        _fire_e2e(
            name=f"e2e [{self.SCENARIO_LABEL}]",
            start=start,
            success=ok,
            exc=None if ok else RuntimeError("timeout or terminal error"),
        )


# --------------------------------------------------------------------------- #
# Concrete user classes                                                       #
# --------------------------------------------------------------------------- #
class SmallUser(_RadiiUserBase):
    weight = 10
    N_POINTS = 100
    SCENARIO_LABEL = "small-100"


class MediumUser(_RadiiUserBase):
    weight = 5
    N_POINTS = 10_000
    SCENARIO_LABEL = "medium-10k"


class LargeUser(_RadiiUserBase):
    """Optional heavy scenario — 100k points generated inline.

    Disabled by default to keep CI runs fast. Enable explicitly with:
        locust -f locustfile.py SmallUser MediumUser LargeUser ...
    """

    weight = 1
    N_POINTS = 100_000
    SCENARIO_LABEL = "large-100k"
    wait_time = between(5, 15)
