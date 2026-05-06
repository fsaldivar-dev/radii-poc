# Performance — Radii POC

Methodology, scenarios, SLOs, and observed results for the Radii POC load
and micro-benchmark suites.

> **Status:** scaffolding. Locust numbers below are filled in the first
> time the suite runs end-to-end (POC has not yet been executed against
> a stable environment). Geometry micro-benchmark numbers are from
> REQ-0052 (Wave 2, agent C).

---

## 1. How to run

### 1.1 Docker Compose (recommended)

The `locust` service ships under the `perf` profile so it does not start
with the default stack.

```bash
# Bring up the application stack first.
docker compose up -d web worker_cpu worker_quick postgres redis ollama

# Headed mode (web UI on http://localhost:8089).
docker compose --profile perf up locust

# Headless mode — fixed schedule, generates HTML report.
docker compose --profile perf run --rm locust \
    -f /mnt/locust/locustfile.py \
    --headless -u 50 -r 5 -t 2m \
    --host http://web:8000 \
    --html /mnt/locust/report.html
```

The compose file mounts `./backend` read-only inside the locust container
at `/mnt/locust/backend` so the load script can import
`quoting.tests.fixtures.json_generator.generate(n)` directly — no payload
files are shipped with the image.

### 1.2 Without Docker (local Python)

```bash
pip install locust
PYTHONPATH=backend locust \
    -f backend/locust/locustfile.py \
    --headless -u 50 -r 5 -t 2m \
    --host http://localhost:8000 \
    --html report.html
```

### 1.3 Selecting scenarios

By default all three user classes run with the weights below. To target
just one scenario, pass the class names positionally:

```bash
locust -f backend/locust/locustfile.py SmallUser MediumUser \
    --headless -u 30 -r 5 -t 1m --host http://localhost:8000
```

### 1.4 Geometry micro-benchmarks (REQ-0052)

```bash
docker compose exec web pytest backend/quoting/tests/bench -q --benchmark-only
# or locally:
cd backend && pytest quoting/tests/bench -q --benchmark-only
```

---

## 2. Scenarios

| User class    | Points (`n`) | Weight | Wait     | Notes                                  |
|---------------|--------------|--------|----------|----------------------------------------|
| `SmallUser`   | 100          | 10     | 1–3 s    | Baseline; tracks API + Ollama overhead.|
| `MediumUser`  | 10 000       | 5      | 1–3 s    | Realistic upload size for the POC.     |
| `LargeUser`   | 100 000      | 1      | 5–15 s   | Stress; payload generated inline.      |

Each user runs the same task: `POST /api/jobs/` with a synthetic JSON
silhouette, then `GET /api/jobs/{id}/` every 1 s until `estado == done`
or 60 s elapses. End-to-end wall-clock time is emitted as a custom
`E2E` request event so it appears alongside HTTP stats in the Locust
report (`e2e [small-100]`, `e2e [medium-10k]`, `e2e [large-100k]`).

---

## 3. SLOs (POC targets)

These are **POC targets** on modest hardware (laptop-class, 8 cores,
16 GB RAM, single Ollama instance with `llama3.1:8b`). They are *not*
production guarantees.

| Metric                                | Target                | Rationale                                                 |
|---------------------------------------|-----------------------|-----------------------------------------------------------|
| `POST /api/jobs/` p95                 | **< 200 ms**          | Pure ingestion — parse + persist + enqueue, no LLM call.  |
| End-to-end p95 (POST → `done`)        | **< 30 s**            | Includes Ollama extraction, dominated by LLM latency.     |
| Sustained throughput                  | **≥ 5 jobs/s**        | Modest hardware, mixed Small/Medium scenarios.            |
| `GET /api/jobs/{id}/` p95             | **< 100 ms**          | Status polling must be cheap.                             |
| Error rate                            | **< 1 %**             | Timeouts and 5xx combined.                                |

---

## 4. Results

### 4.1 Geometry micro-benchmarks (REQ-0052)

`area`, `perimeter`, `bbox`, `centroid` over closed polygons. Linear
scaling in `n` confirmed across four orders of magnitude.

| Points (`n`) | Time per call | Throughput (Mpts/s) |
|--------------|---------------|---------------------|
| 100          | 20.5 µs       | ~4.9                |
| 1 000        | 207 µs        | ~4.8                |
| 10 000       | 2.08 ms       | ~4.8                |
| 100 000      | 21.4 ms       | ~4.7                |

**Takeaway:** geometry is *not* a bottleneck at POC scale. Even at
100 k points the geometric pass adds ~21 ms — two orders of magnitude
below the Ollama call.

### 4.2 Locust load test (POST + polling)

Filled on first execution of the suite. Targets above are the bar.

| Scenario      | RPS  | POST p50 | POST p95 | E2E p50 | E2E p95 | E2E p99 | Errors |
|---------------|------|----------|----------|---------|---------|---------|--------|
| `SmallUser`   | TBD  | TBD      | TBD      | TBD     | TBD     | TBD     | TBD    |
| `MediumUser`  | TBD  | TBD      | TBD      | TBD     | TBD     | TBD     | TBD    |
| `LargeUser`   | TBD  | TBD      | TBD      | TBD     | TBD     | TBD     | TBD    |

Update this table after each baseline run; commit `report.html` (or
the relevant CSV) under `docs/perf-runs/<date>/` for traceability.

---

## 5. Bottlenecks identified

1. **Ollama (primary).** End-to-end time is dominated by the LLM
   extraction step. On laptop-class hardware `llama3.1:8b` regularly
   takes 5–25 s per request and is single-threaded per Ollama instance,
   so concurrency is capped by the number of model replicas, not by
   Django/Celery. This is the SLO-driving factor for E2E p95.
2. **Polling cost.** `GET /api/jobs/{id}/` is cheap individually but
   N×(duration/1 s) hits accumulate. With 50 concurrent users and
   ~15 s jobs that is ~750 polls per cycle. Acceptable at POC scale,
   but a websocket / long-poll path is worth considering at 10×.
3. **Payload size for `LargeUser`.** 100 k-point JSON payloads are
   ~3–4 MB; the parse step (`JobCreateSerializer`) is the next
   non-LLM hot path. Geometry itself is fine (see 4.1).
4. **Single Postgres + single Redis.** Not a bottleneck at the POC
   target throughput (≥5 jobs/s) but no headroom either; both are
   first to saturate when LLM latency is mocked out.

---

## 6. Next steps

- See [`scaling-10k.md`](./scaling-10k.md) for the path from POC
  hardware to ~10 k jobs/day: horizontal Ollama replicas behind a
  load balancer, per-tenant queues, switch from polling to SSE/WS
  for status, and a separate `worker_cpu` pool for the geometry pass.
- Wire a Prometheus exporter into the Locust listener so the custom
  `E2E` events flow into Grafana alongside Django middleware metrics.
- Add a regression gate in CI: fail the build if geometry micro-bench
  p95 regresses by > 20 % vs. the baseline in section 4.1.
