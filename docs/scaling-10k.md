# Escalado a 10,000 Cotizaciones Simultáneas — Radii POC → Producción

> **Objetivo:** cómo el POC (Django + DRF + Celery + Postgres + Redis + Ollama
> + React polling) evoluciona para sostener **10,000 cotizaciones concurrentes**
> y **~10,000 jobs/min** en pico. Cada decisión incluye su cálculo
> back-of-envelope y la alternativa descartada.

## 0. Resumen ejecutivo

- POC actual: ~5–10 cotizaciones/min en un nodo. Para 10k/min hay tres cuellos
  a romper: ingesta, inferencia LLM y broker de mensajería.
- **Ingesta:** Django sale del path del binario CAD — presigned PUT a S3, solo
  metadata por API. Reduce ancho de banda del API tier 1–2 órdenes.
- **LLM:** Ollama → **vLLM con continuous batching** en GPUs L4. Necesarias
  **~15 GPUs L4** para 10k/min con SLO p95<8s. Alternativa: **Bedrock Haiku**
  (días a producción, ~3–5x costo unitario, no escala económicamente >5k/min).
- **Broker:** Redis single-node → **RabbitMQ cluster (quorum queues)**.
- **Postgres:** primary + 2 read replicas, particionado por `created_at`
  mensual, retención fría a S3/Parquet a 90 días.
- **Backpressure + idempotencia + cache + WebSockets + observabilidad:**
  condición necesaria — sin ellos el sistema colapsa, no degrada.
- **Capacidad estimada:** 240 vCPU parse, 15 GPUs L4 LLM, ~4 vCPU quick,
  3 nodos RabbitMQ, 1+2 Postgres, Redis cache. **~USD 25k/mes self-host**
  vs **>USD 200k/mes** con Bedrock a 10k/min sostenido.

---

## 1. Upload directo a S3 con presigned URLs

### Problema

POC: cliente envía multipart 2–50 MB → Django guarda en MEDIA → encola Celery.
A 10k concurrentes con archivo medio de 20 MB, Django mantiene **~200 GB en
vuelo** y bloquea workers gunicorn por segundos, ahogando endpoints ligeros.

### Diseño objetivo

```
1. POST /api/quotes/init    → Django emite presigned PUT
                              { upload_url, object_key, job_id }
2. PUT <upload_url>         → cliente sube directo a S3 (bypass API tier)
3. POST /api/quotes/{id}/submit → Django HeadObject + encola parse_geometry
```

### Detalles técnicos

- `boto3.generate_presigned_url("put_object", ...)` con TTL 5 min,
  `Content-Length-Range` para rechazar > 100 MB.
- SSE-KMS con CMK por tenant en multi-tenant.
- Post-upload Django hace `HeadObject` antes de encolar; si falla, no se crea
  Job. Idempotente por `idempotency_key`.
- S3 EventBridge → Lambda con clamav antes de marcar apto. `parse_geometry`
  corre con seccomp restringido (parsers DWG/STEP son superficie de ataque).
- CORS S3 limitado al dominio del frontend.

**Impacto:** API tier pasa de IO/CPU bound a stateless puro (~2–3 ms/req vs
200–2000 ms). Habilita uploads reanudables con S3 multipart, crítico para
usuarios en planta con red inestable.

---

## 2. Pools separados de workers (CPU vs LLM con GPU)

Las tres colas existen pero corren en los mismos nodos: un pico de
`parse_geometry` ahoga al worker `io_llm` aunque este sea IO-wait.

### Topología objetivo

| Pool             | Cola         | Hardware           | Concurrencia/nodo | Justificación                                   |
|------------------|--------------|--------------------|-------------------|-------------------------------------------------|
| `parse-cpu`      | `cpu_heavy`  | c7i.4xlarge (16 vCPU) | `--concurrency=14 --pool=prefork` | parse_geometry es CPU-bound (mesh, BREP)        |
| `llm-gpu`        | `io_llm`     | g6.xlarge (L4 24GB) | 1 worker proceso, batching interno vLLM | 1 GPU = 1 réplica de modelo, batching agrupa |
| `quick-io`       | `quick`      | c7i.large (2 vCPU) | `--concurrency=50 --pool=gevent` | build_quote es IO/JSON, gevent ideal            |
| `beat/scheduler` | (interno)    | t3.small           | 1 instancia HA                | Celery beat con `redbeat` (lock en Redis)       |

### Por qué prefork vs gevent

- `parse_geometry` usa OpenCascade/occt en C++ (GIL no estorba) pero cada
  proceso ocupa 300–500 MB con geometría cargada — gevent descartado. Prefork
  con `worker_max_tasks_per_child=50` mitiga leaks de parsers nativos.
- `build_quote` es aritmética + 1–2 queries + JSON, 50–200 ms IO-bound. Gevent
  c=50 saca ~100x más throughput por core.

### Aislamiento GPU

- 1 pod = 1 GPU, sin MPS. vLLM ocupa ~80% VRAM con su KV cache; compartir =
  OOM impredecible.
- HPA en Kubernetes/KEDA escala por **profundidad de cola RabbitMQ**, no por
  GPU util (métrica engañosa con batching).

**Antipatrón evitado:** un worker escuchando múltiples colas
(`-Q cpu_heavy,io_llm,quick`) — un task lento en `cpu_heavy` consume slots
que deberían atender `quick`. Cada pool escucha una sola cola.

---

## 3. Reemplazo de Ollama por vLLM/TGI o API gestionada

### Por qué Ollama no escala

Ollama (sobre llama.cpp) sirve un request a la vez por modelo. POC con
Llama-3.1-8B en M2 Pro: ~25 tok/s, ~16s para 400 tokens de salida, sin
batching. 10k jobs/min necesitarían ~160 instancias Ollama paralelas — absurdo.

### Cálculo back-of-envelope (anchor de §11)

Por job: prompt entrada **~2,500 tokens** (CAD JSON normalizado + system),
salida estructurada **~400 tokens**. Modelo: Llama-3.1-8B AWQ-Int4 en L4 24GB.

Throughput vLLM en L4 con continuous batching: prefill ~3,500 tok/s, decode
~2,200 tok/s agregados batch 16. Por job a batch lleno:

- Prefill: 2500/3500 = **0.71 s**
- Decode amortizado: 400/(2200/16) = **2.9 s**
- Total efectivo: **3.6 s/slot** → batch 16 → **~266 jobs/min/GPU**

10k/min estricto: **38 GPUs L4**. Pero 10k concurrentes ≠ 10k/min sostenido.
Con SLO p95<30s y tasa real ~2000/min: **8 GPUs L4** + headroom 50% = 12.
Provisionamos **12–16** y autoscale hasta 24.

### Tradeoff: vLLM auto-hospedado vs API gestionada (Claude Haiku)

| Eje                    | vLLM en L4                          | Claude Haiku API                   |
|------------------------|-------------------------------------|------------------------------------|
| Costo unitario         | ~$0.0008/job (GPU $0.80/h amortizada) | ~$0.003–0.005/job (input+output)  |
| Latencia p50           | 2–4 s                               | 1–2 s (mejor)                      |
| Latencia p99           | 8–12 s (cola batch)                 | 3–5 s (más estable)                |
| Calidad extracción     | 8B lo bastante para schema fijo     | Significativamente mejor en edge cases |
| Operación              | GPUs, drivers, OOM, vLLM upgrades   | Cero operación                     |
| Privacidad / on-prem   | Posible (cliente industrial)        | Imposible sin Bedrock VPC          |
| Rate limits            | Tu hardware, tu límite              | Tier de cuenta — riesgo en picos   |
| Tiempo a producción    | 2–4 semanas                         | 2 días                             |

**Recomendación:** arquitectura híbrida.
- Fase 1 (lanzamiento): Bedrock Haiku con **prompt caching** del system +
  few-shot (corta 60–80% del costo de input). Días a producción.
- Fase 2 (>5k jobs/min o cliente on-prem): vLLM detrás del mismo
  `LLMClient` (Pydantic schema compartido). Bedrock queda como **fallback**
  cuando vLLM emite JSON inválido tras 2 retries.

### Detalles vLLM (self-host)

- Flags: `--enable-chunked-prefill --max-num-batched-tokens 8192 --max-num-seqs 32`.
- **Structured output:** `--guided-decoding-backend outlines` con JSON schema
  → elimina ~95% de retries por JSON malformado.
- Speculative decoding con modelo draft 1B → 1.4–1.8x decode speedup.
- TGI es alternativa válida pero vLLM tiene mejor batching dinámico (2025).

---

## 4. Cluster Redis vs RabbitMQ para colas

### Lo que rompe en Redis single-node

- AOF every-second pierde ~1s en crash → a 10k/min son ~165 tasks perdidos
  por incidente. Inaceptable para cotizaciones ya confirmadas.
- 10k jobs en vuelo + retries + ETA + result backend cruzan 20 GB RSS;
  `BGSAVE` causa stalls visibles.
- Sin priority queues reales (se simulan con N listas, sin FIFO global).

### Comparación

| Eje                          | Redis Cluster              | RabbitMQ (quorum queues, 3 nodos) |
|------------------------------|----------------------------|-----------------------------------|
| Garantías de durabilidad     | AOF, no replicación síncrona real para Celery | Quorum (Raft), `confirm` mode = at-least-once duro |
| Throughput                   | 100k+ msg/s                | 30–50k msg/s — más que suficiente para 10k/min |
| Profundidad de cola visible  | `LLEN` exacto              | Management API, métricas Prometheus nativas |
| Backpressure / flow control  | Manual                     | Built-in (TCP credit)             |
| DLX (dead letter)            | Manual                     | Nativo, central para retries      |
| Operación                    | Más simple (1 binario)     | Más complejo (Erlang, mnesia)     |
| Ecosistema Celery            | Excelente                  | Excelente (broker original)       |

**Decisión:** RabbitMQ con quorum queues para `cpu_heavy`, `io_llm`, `quick`.
Razones específicas: (1) `extract_with_ollama` cuesta segundos de GPU —
perder un task = pago de inferencia recomputado; (2) DLX nos da `failed_jobs`
gratis sin tabla extra; (3) métricas Prometheus nativas son la base del
backpressure (§6) y del autoscaler.

**Redis se mantiene** solo para: cache de cotizaciones (§7), sessions /
rate limiting (django-ratelimit), locks distribuidos (§10) vía Redlock.

---

## 5. Postgres: read replicas, particionado, retención

### Modelado del problema

`jobs` crece ~6M filas/día en pico (~1.5 GB/día con `result_json`). En 90
días: **540M filas, ~135 GB**. Sin particionado, índices inservibles, VACUUM
eternos, `count(*)` mata al primary.

### Diseño

```sql
CREATE TABLE jobs (
    id              BIGINT GENERATED ALWAYS AS IDENTITY,
    idempotency_key TEXT NOT NULL,
    status          job_status NOT NULL,
    payload_hash    TEXT NOT NULL,        -- ver §7 cache
    s3_key          TEXT NOT NULL,
    result_json     JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at     TIMESTAMPTZ,
    PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

-- Particiones mensuales gestionadas por pg_partman
CREATE TABLE jobs_2026_05 PARTITION OF jobs
  FOR VALUES FROM ('2026-05-01') TO ('2026-06-01');

CREATE INDEX ON jobs_2026_05 (idempotency_key);
CREATE INDEX ON jobs_2026_05 (payload_hash) WHERE status = 'done';
CREATE INDEX ON jobs_2026_05 (status, created_at) WHERE status IN ('queued','running');
```

Notas:
- **Índice parcial sobre estados activos** (`queued`, `running`): cardinalidad
  < 10k → cabe en RAM aunque la tabla pese 100 GB. Lo consulta el dashboard.
- PK compuesta `(id, created_at)` obligatoria con particionado por rango.

### Read replicas

1 primary `r7i.4xlarge` (gp3 io2 12k IOPS) + 2 réplicas `r7i.2xlarge`
(streaming, sync a 1, async a 2). Django con `DATABASE_ROUTERS`: lecturas del
dashboard y `/quotes/{id}` a réplicas; writes y `select_for_update`
(idempotencia) al primary. Lag típico ~200 ms; **read-your-writes** forzando
primary 2s tras POST (cookie/header). Réplica sync opcional para reportes
financieros.

### Retención y connection pooling

- 90 días hot. Después: COPY a Parquet en S3 (Athena/Glue) + DROP partición —
  100x más barato y suficiente para auditoría.
- **PgBouncer** transaction mode entre Django/Celery y Postgres. Target: ~200
  conexiones reales al primary, multiplexando ~10k workers lógicos.

---

## 6. Backpressure: 503 + Retry-After

Sin backpressure → fallo en cascada clásico: cola crece, p99 explota,
clientes reintentan, API cae, RabbitMQ OOM.

### Política

Variables de control (Prometheus, leídas cada 5s):
- `q_io_llm_depth`: profundidad de la cola LLM.
- `q_io_llm_oldest_age`: edad del mensaje más viejo.
- `gpu_inflight_seqs`: secuencias activas en vLLM.

Reglas de admisión en el endpoint `POST /api/quotes/submit`:

```python
THRESH_SOFT = 500   # por GPU disponible
THRESH_HARD = 2000  # cierra el grifo

depth_per_gpu = q_io_llm_depth / active_gpus

if depth_per_gpu > THRESH_HARD:
    return Response(status=503, headers={
        "Retry-After": str(estimated_drain_seconds()),
        "X-Queue-Depth": str(q_io_llm_depth),
    })
elif depth_per_gpu > THRESH_SOFT:
    # admisión probabilística (load shedding gradual)
    if random() < (depth_per_gpu - THRESH_SOFT) / (THRESH_HARD - THRESH_SOFT):
        return Response(status=503, headers={"Retry-After": "5"})
```

### Cómo se calcula `Retry-After`

```
estimated_drain_seconds = (q_io_llm_depth - THRESH_SOFT * active_gpus)
                          / (active_gpus * jobs_per_gpu_per_sec)
```

con `jobs_per_gpu_per_sec ≈ 4.4` (de §3). Si depth=20k, gpus=12:
`(20000 - 6000) / (12 * 4.4) ≈ 265 s ≈ 4.4 min`. El cliente recibe
`Retry-After: 270` y el SDK del frontend lo respeta con jitter.

### Token bucket por tenant + circuit breaker

- `django-ratelimit` aplica buckets Redis por tenant (100 jobs/min plan
  estándar) para evitar que un tenant agote la capacidad global.
- Circuit breaker downstream: si vLLM/Bedrock devuelve 5xx > 30s, el worker
  abre el circuito y conmuta al fallback (Bedrock si primario era vLLM, o
  cotización parcial con `status=degraded`).

---

## 7. Cache de cotizaciones por hash del JSON normalizado

### Observación clave

En clientes industriales reales se observa **30–60% hit rate** en cache de
extracción: mismo CAD + mismos parámetros, distinto request_id.

### Diseño

```python
def normalize_payload(cad_json, params) -> dict:
    return {
        "geometry_features": canonicalize(cad_json["features"]),  # orden estable
        "material": params["material"].lower().strip(),
        "tolerance_class": params["tolerance"],
        "model_version": MODEL_VERSION,         # invalida cache en upgrade
        "prompt_version": PROMPT_VERSION,       # idem
    }

def payload_hash(payload) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
```

### Storage del cache

- **L1 (Redis):** TTL 24h, ~50 GB de RAM, key = `quote:{hash}`, value =
  `result_json` comprimido con zstd (~70% reducción). Capacidad ≈ 5M entradas.
- **L2 (Postgres jobs.payload_hash):** índice parcial donde `status='done'`.
  Queryable, sirve para cold-start del cache tras flush de Redis.

### Flujo

```
submit → normalize → hash
                       │
                       ▼
                  Redis GET hash
                  ├─ HIT  → devolver result_json, status="done(cached)"
                  └─ MISS → SETNX hash "computing" + encolar
                            otros submits con mismo hash en ventana de
                            ejecución se quedan suscritos al pub/sub del job
```

Esto evita el **thundering herd** de 100 clientes pidiendo la misma cotización
nueva: solo el primero entra al pipeline, los demás esperan el resultado del
primero (request coalescing).

### Invalidación

- Versionar `MODEL_VERSION` y `PROMPT_VERSION` en la clave. Cambiar el modelo
  invalida automáticamente todo el cache, sin script de purge.
- TTL 24h actúa como red de seguridad si una bug introduce un resultado malo.

### Impacto económico

A 50% hit rate y 10k/min sostenido: **5,000 jobs/min ahorrados** en GPU.
Con costo $0.0008/job → **$240/h ahorrados en pico** = ~$5k/mes.
El cache se paga solo en una semana.

---

## 8. WebSockets (Channels) en lugar de polling

### Por qué el polling actual no escala

Polling cada 2s con 10k jobs activos = **5,000 req/s** solo para estado.
Cada uno cruza ALB, gunicorn, middleware auth, query Postgres (~5 ms CPU) →
**25 cores dedicados a polling** + 5000 q/s en Postgres saturando el pool.

### Diseño con Django Channels

```
Cliente ──wss://api/ws/jobs──▶  Daphne / uvicorn (ASGI)
                                    │
                                 channel layer (Redis pub/sub)
                                    │
Worker Celery (build_quote) ──▶  group_send("user_<id>", {...})
                                    │
                                    ▼
                                 Cliente recibe push
```

### Detalles y capacidad

- Channel layer en Redis (DB separado del cache), solo pub/sub.
- Suscripción granular: cliente se une a grupo `user_<id>` + `job_<id>` por
  job abierto. Worker hace `async_to_sync(channel_layer.group_send)` en
  transición de estado.
- Auth WS: JWT en query string validado en `connect`, refresco en banda.
- **Fallback SSE** para clientes con proxies que matan WS (suficiente para
  flujo unidireccional server→client).
- Daphne con uvloop sostiene ~5–10k WS/proceso (~1 GB RAM). 10k clientes →
  **2–3 c7i.xlarge** detrás de ALB con sticky sessions.
- Backstop: cliente hace polling cada 30s como heartbeat (333 req/s, trivial).

---

## 9. Observabilidad: Prometheus + Grafana + métricas Celery

### Stack

```
Workers/API ──/metrics──▶  Prometheus  ──▶  Grafana
                              │
                              ▼
                          Alertmanager ──▶ PagerDuty / Slack
Logs ──▶ Loki / CloudWatch
Traces ──▶ OpenTelemetry → Tempo / Jaeger
```

### Métricas que importan (no las default)

Por tarea Celery (vía `celery-prometheus-exporter` + custom):
- `celery_task_duration_seconds{task,queue,status}` (histograma).
- `celery_task_runs_total{task,status}` (counter).
- `celery_queue_length{queue}` (gauge, **clave para HPA y backpressure**).
- `celery_queue_oldest_age_seconds{queue}` (gauge — detecta starvation).

LLM:
- `vllm_request_latency_seconds{phase=prefill|decode}`.
- `vllm_kv_cache_usage_ratio` — predictor temprano de OOM.
- `llm_json_parse_failures_total` (lo que termina en retry).
- `llm_tokens_total{direction=in|out}` para costo.

Negocio:
- `quote_submitted_total{tenant}`.
- `quote_cache_hit_ratio` (recording rule).
- `quote_e2e_latency_seconds` (desde POST submit hasta WS push final).

### SLOs declarados

| SLO                                          | Objetivo |
|----------------------------------------------|----------|
| Disponibilidad API submit                    | 99.9%    |
| p95 latencia E2E (sin cache)                 | < 8 s    |
| p99 latencia E2E                             | < 20 s   |
| Tasa de errores 5xx                          | < 0.1%   |
| % tasks que terminan en DLX                  | < 0.5%   |

Error budgets se monitorean en Grafana; al consumir 50% del budget mensual,
freeze de deploys de features (solo bugfixes).

### Trazas distribuidas

OpenTelemetry instrumenta Django, Celery, httpx (vLLM/Bedrock) y SQL.
`trace_id` se propaga via header → headers Celery → spans worker. Una traza
muestra `submit → parse → llm → build_quote → ws` en una sola línea de tiempo.

---

## 10. Idempotencia: jobs con `idempotency_key`

### Problema

Reintentos del cliente, retries at-least-once de RabbitMQ, doble click,
navegadores que reenvían POST tras 502 → duplicados. A 10k/min sin
idempotencia: se cobra dos veces, se duplica inferencia cara, el dashboard
miente.

### Contrato API

Cliente envía header `Idempotency-Key: <uuid v4>` en
`POST /api/quotes/submit`. Middleware:

```python
key = request.headers["Idempotency-Key"]
with redis.lock(f"idem:{key}", timeout=30, blocking_timeout=2):
    cached = redis.get(f"idem-resp:{key}")
    if cached:
        return reconstruct_response(cached)
    response = self.get_response(request)
    if 200 <= response.status_code < 500:
        redis.setex(f"idem-resp:{key}", 24*3600, serialize(response))
    return response
```

### Idempotencia a nivel de pipeline (no solo API)

El task Celery también es idempotente:

```python
@app.task(bind=True, autoretry_for=(TransientError,),
          retry_backoff=True, retry_jitter=True, max_retries=5)
def extract_with_ollama(self, job_id):
    with advisory_lock(job_id):
        job = Job.objects.select_for_update().get(id=job_id)
        if job.status in ("done", "failed"):
            return job.result_json   # no-op, ya se hizo

        job.status = "running"
        job.save(update_fields=["status"])
        try:
            result = call_llm(job.payload)
            job.result_json = result
            job.status = "done"
            job.save()
            return result
        except PermanentError:
            job.status = "failed"
            job.save()
            raise
```

`select_for_update` + advisory_lock por `job_id` previene doble ejecución
concurrente. El check `if status in done/failed` evita repetir la llamada
LLM cara si el task se reintentó tras crash post-write.

### Tabla `idempotency_keys`

```sql
CREATE TABLE idempotency_keys (
    key             TEXT PRIMARY KEY,
    request_hash    TEXT NOT NULL,
    response_status INT,
    response_body   JSONB,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

Misma `key` con distinto `request_hash` → **409 Conflict** (cliente reusó la
key con payload distinto = bug del cliente). Esta validación distingue
idempotencia real de caching sucio.

---

## 11. Plan de capacidad: cuántos workers/cores para 10k jobs/min

### Asunciones

- Carga: 10,000 jobs/min sostenidos = **167/s**.
- 10k concurrentes con E2E p95 < 8s → throughput de cierre 1250/s = capacidad
  pico holgada. Provisionamos para 167/s + headroom 50%.
- **Cache hit:** 40% conservador → 100 jobs/s al pipeline LLM (6000/min).
- Latencias: `parse` 1.5s CPU · `extract` 3.6s/slot vLLM batch 16 · `build`
  0.15s IO.

### Cálculo por etapa

**Parse (CPU):** 100 jobs/s ÷ 0.67 jobs/s/core = 150 cores; con headroom 30%
y eficiencia prefork 80% → **240 vCPU = 15 × c7i.4xlarge ≈ $7,700/mes**.
Si optimizamos `parse_geometry` a 0.8s → 8 nodos. Vale la pena invertir.

**LLM (GPU):** 100 jobs/s ÷ 4.4 jobs/s/GPU = 22.7; con headroom y batch real
~10 → **30 GPUs L4 on-demand $17,400/mes**, reservadas 1 año $10,400/mes.
Con cache hit 70% real (clientes recurrentes): **15 GPUs**.

**Quick (IO):** 25 core-s/s con prefork = ~3 cores con gevent c=50 →
**2 × c7i.large ≈ $50/mes**.

**Web (Django + Channels):** Submit 167 req/s con worker ~10ms → 4 workers ×
4 nodos = 1600 req/s capacidad. Daphne 2–3 × c7i.xlarge para 10k WS. **~$700/mes**.

**Datos:** RDS `db.r7i.4xlarge` primary + 2 × `r7i.2xlarge` replicas, gp3
io2 1 TB ≈ **$3,500/mes**. ElastiCache Redis `r7g.xlarge` × 2 = **$650/mes**.
Amazon MQ cluster 3 × mq.m5.large = **$700/mes**. S3 ~10 TB hot **$400/mes**.

### Total estimado

| Componente              | Coste mensual aprox |
|-------------------------|----------------------|
| Workers parse-cpu       | $7,700               |
| GPUs LLM (vLLM L4 × 15) | $10,400 (reservadas)|
| Workers quick           | $50                  |
| Web + WebSocket         | $700                 |
| Postgres + replicas     | $3,500               |
| Redis                   | $650                 |
| RabbitMQ                | $700                 |
| S3 + egress             | $400                 |
| Observability (Grafana Cloud / managed) | $500     |
| **Total self-host**     | **~$24,600/mes**     |

**Variante con Bedrock Haiku** en lugar de vLLM:
- 6000 LLM calls/min × 60 × 24 × 30 = ~260M calls/mes.
- ~1.5k tokens efectivos in (con prompt caching) + 400 out por call.
- A pricing Haiku 3.5 (~$0.80 / 1M in, $4 / 1M out): **~$520k/mes**.
- Optimizando con prompt caching y truncando contexto: ~$200–300k/mes.

> Esto muestra por qué a esta escala self-host se vuelve obligatorio.
> Bedrock es perfecto en fase 1 (≤2k jobs/min) y antieconómico a 10k/min.

### Plan de autoscaling

HPA/KEDA por profundidad de cola (RabbitMQ exporter → Prometheus). Triggers:
`parse-cpu` up si `q_cpu_heavy/replicas > 50` (down < 10); `llm-gpu` up si
`q_io_llm/replicas > 200`, max 30, **cooldown 10 min** (cold start GPU 2–4
min, no oscilar); `quick-io` por CPU clásico. **Spot** para parse-cpu (tasks
cortos, retries baratos); **nunca spot para GPU LLM** (reclaim destruye
batches de 16 secuencias).

---

## 12. Diagrama ASCII de la arquitectura escalada

```
                                      ┌────────────────────────┐
                                      │  CloudFront + WAF      │
                                      └──────────┬─────────────┘
                                                 │
                                                 ▼
                              ┌────────────────────────────────────┐
                              │        ALB (multi-AZ)              │
                              └──┬──────────────┬──────────────────┘
                                 │ HTTPS        │ WSS
                                 ▼              ▼
                  ┌──────────────────────┐  ┌──────────────────────┐
                  │  Django API tier     │  │  Daphne (Channels)   │
                  │  (gunicorn × N)      │  │  WebSockets push     │
                  │  • init/submit       │  │  Group: user_X,job_Y │
                  │  • presigned S3      │  └──────────┬───────────┘
                  │  • idempotency MW    │             │
                  │  • backpressure 503  │             │ pub/sub
                  └─────────┬────────────┘             │
                            │                          │
                            │ enqueue                  │
                            ▼                          ▼
                   ┌────────────────────────────────────────────────┐
                   │     RabbitMQ cluster (3 nodos, quorum queues)  │
                   │     cpu_heavy │ io_llm │ quick │ DLX           │
                   └────┬─────────────────┬──────────────┬──────────┘
                        │                 │              │
                        ▼                 ▼              ▼
              ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐
              │ parse-cpu pool  │  │ llm-gpu pool    │  │ quick-io     │
              │ c7i.4xlarge ×15 │  │ g6.xlarge × 15  │  │ c7i.large×2  │
              │ prefork c=14    │  │ vLLM L4 batched │  │ gevent c=50  │
              └────────┬────────┘  └────────┬────────┘  └──────┬───────┘
                       │                    │                  │
                       │                    │ cache lookup     │
                       │                    ▼                  │
                       │           ┌────────────────┐          │
                       │           │ Redis (cache + │◀─────────┤
                       │           │ channel layer +│          │
                       │           │ idem locks)    │          │
                       │           └────────────────┘          │
                       │                                       │
                       └────────────┬──────────────────────────┘
                                    │ writes / reads
                                    ▼
                  ┌──────────────────────────────────────────┐
                  │    PgBouncer (transaction mode)          │
                  └────┬───────────────────────────┬─────────┘
                       │ writes                    │ reads
                       ▼                           ▼
                ┌──────────────┐          ┌─────────────────┐
                │ PG primary   │ ◀─repl── │ PG replicas × 2 │
                │ partitioned  │          └─────────────────┘
                │ jobs by date │
                └──────┬───────┘
                       │ archive > 90d
                       ▼
                ┌──────────────────────────────────────┐
                │  S3 (CAD uploads + cold Parquet)     │
                │  + Athena/Glue para auditoría        │
                └──────────────────────────────────────┘

   Observabilidad transversal:
   Prometheus  ◀── /metrics ── todos los componentes
       │
       ├── Grafana (dashboards SLO)
       └── Alertmanager → PagerDuty
   OpenTelemetry → Tempo (traces)
   Loki / CloudWatch (logs)
```

---

## 13. Qué cambia del POC, qué se mantiene

### Se mantiene (el POC acertó en estructura)

- **Pipeline conceptual** parse → extract → build_quote: la separación por
  costos (CPU/IO-LLM/quick) es lo que permite escalar pool por pool. No se
  rediseña.
- **DRF + serializers + viewsets:** sólidos para 10k/min sin cambios.
- **Celery** como orquestador (cambia el broker, no el framework).
- **React frontend:** misma UI; solo cambia el transporte (WS vs polling).
- **Modelo `Job` / máquina de estados:** mismos enums; se particiona la tabla
  y se añaden `payload_hash`, `idempotency_key`.
- **Tests existentes:** la mayoría siguen pasando — la lógica de negocio
  no se mueve.

### Cambia (POC → producción)

| Pieza               | POC                         | Producción 10k                        |
|---------------------|-----------------------------|---------------------------------------|
| Upload              | multipart a Django          | Presigned PUT directo a S3            |
| Storage objetos     | disco local / MEDIA         | S3 + lifecycle a Glacier              |
| LLM                 | Ollama local single-stream  | vLLM en GPU L4 con batching, o Bedrock|
| Broker              | Redis single-node           | RabbitMQ cluster (quorum queues)      |
| Cache               | (no existía)                | Redis L1 + Postgres L2 con request coalescing |
| DB                  | Postgres single             | Primary + 2 replicas, particionado    |
| Pool de workers     | Mismo nodo, 3 colas         | 3 pools en hardware separado, autoscale |
| Realtime UI         | Polling 2s                  | WebSockets (Channels) + SSE fallback  |
| Idempotencia        | Implícita / inexistente     | `Idempotency-Key` + lock distribuido + advisory_lock |
| Observabilidad      | print/log + admin Django    | Prometheus + Grafana + OTel + alerting|
| Backpressure        | (no existe)                 | 503 + Retry-After + load shedding probabilístico |
| Deployment          | docker-compose              | Kubernetes (EKS) + KEDA + spot mix    |
| Secrets             | .env                        | AWS Secrets Manager + IRSA            |
| CI/CD               | manual                      | GH Actions + ArgoCD + canary 5%/95%   |

### Riesgos y mitigaciones

1. **Cold start GPU 2–4 min:** keep-warm mínimo 4 GPUs + 5 min de buffer en
   cola antes de scale-up agresivo.
2. **Calidad LLM 8B en CADs raros:** monitorear
   `llm_json_parse_failures_total` por tenant, fallback automático a Bedrock.
3. **Costo GPU ~$10k/mes:** cache agresivo (§7) + AWQ-Int4. fp16 dobla.
4. **Hot tenant:** weighted fair queuing con consistent-hash exchange por
   tenant + buckets §6.
5. **Vendor lock-in:** abstracción `LLMClient` con dos backends mantiene
   puerta abierta.

### Migración (no big-bang)

| Sprint | Entregable |
|--------|-----------|
| 1–2 | S3 presigned + idempotency keys + WebSockets (sin tocar workers) |
| 3 | RabbitMQ dual-write con feature flag + cache cotizaciones |
| 4 | Postgres particionado + replicas (`pg_partman`, backfill controlado) |
| 5–6 | vLLM detrás de `LLMClient`, A/B vs Ollama por flag, Bedrock fallback |
| 7 | Backpressure + observability + SLOs publicados |
| 8 | Load test 10k/min con k6/Locust + rollout gradual 5%→25%→100% (2 sem) |

Cada sprint deja al sistema deployable. Ningún paso requiere reescribir el
siguiente — prueba de que el POC fue diseñado bien.

---

## 14. Cierre

El POC tiene la **forma correcta**: tres etapas, tres colas, tres perfiles de
carga. El camino a 10k es **especialización de cada capa**, no rewrite —
cada componente se reemplaza por su versión escalable sin mover el contrato
del pipeline. La migración es **incremental, medible y reversible por feature
flags**.

Business case: ~$25k/mes self-host se justifica desde ~50k cotizaciones de
pago/mes ($1–2 c/u). Por debajo, Bedrock Haiku domina. La arquitectura
soporta ambos modos sin recompilar — esa flexibilidad es el verdadero entregable.
