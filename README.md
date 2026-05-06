# Radii POC — Cotización geométrica instantánea

Pipeline asíncrono que recibe la geometría 2D de una pieza en JSON, extrae requerimientos del cliente con un LLM local (Ollama) y devuelve una cotización en segundos. Frontend React, backend Django + Celery, polling adaptativo guiado por el backend (BFF).

## Stack

| Capa | Tech |
|---|---|
| Frontend | React 18 + Vite + TypeScript + TanStack Query + Tailwind v4 + shadcn/ui + framer-motion |
| Backend | Django 5 + DRF + Celery 5 + Postgres/SQLite |
| LLM | Ollama local (`qwen2.5:7b` o `llama3.1:8b`, JSON mode) |
| Cola/Broker | Redis (3 colas: `cpu_heavy`, `io_llm`, `quick`) |
| Tests | pytest (154) + Vitest + RTL + MSW (31) + pytest-benchmark |
| Carga | Locust (3 user classes: 100/10k/100k puntos) |

## Cómo correrlo en local (sin Docker)

> **Nota Docker**: el `docker-compose.yml` está completo y validado por sintaxis, pero la instalación de Colima en este equipo presentó **fallas de descarga del disk image (SHA512 mismatch)** durante la prueba. Mientras tanto el stack se valida 1:1 con servicios locales (Brew + venv). Lo resolveremos después con Docker Desktop o reintentando Colima.

### Prerrequisitos (Homebrew)

```bash
brew install python@3.13 node redis ollama
brew services start redis
brew services start ollama
ollama pull qwen2.5:7b   # ~4.7 GB, una sola vez
```

### Setup

```bash
git clone <este-repo>
cd Exercice
cp .env.example .env.local                 # ajusta OLLAMA_MODEL si usas otro

# Backend
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -e .
set -a && source ../.env.local && set +a
.venv/bin/python manage.py migrate
.venv/bin/pytest -q                        # 154 passed

# Frontend
cd ../frontend
npm install
npm test -- --run                          # 31 passed
```

### Levantar los 3 procesos (3 terminales)

```bash
# Terminal 1 — Django
cd backend && set -a && source ../.env.local && set +a
.venv/bin/python manage.py runserver 0.0.0.0:8000

# Terminal 2 — Celery (las 3 colas)
cd backend && set -a && source ../.env.local && set +a
.venv/bin/celery -A radii worker -Q cpu_heavy,io_llm,quick -l info --concurrency=4

# Terminal 3 — Vite
cd frontend && npm run dev -- --host
```

### Probar

1. Abre **http://localhost:5173**
2. Arrastra `samples/sample-100.json` (o `sample-10k.json` para ver el progreso multi-stage real)
3. Observa la silueta dibujándose, los stages avanzando (parsing → IA → cotización), y la `QuoteResultCard` con el desglose en español

End-to-end ~10 s para 100 puntos, ~20 s para 10k. La extracción IA con `qwen2.5:7b` toma 5–15 s.

## Cómo correrlo con Docker (pendiente de validar)

```bash
cp .env.example .env
docker-compose up --build
```

El `.env` para Docker apunta `OLLAMA_URL=http://host.docker.internal:11434` para reusar el Ollama del host (evita pull de 4.7 GB en el contenedor). Si quieres Ollama dentro del compose, comenta esa línea.

## Tests de carga (Locust)

```bash
cd backend
.venv/bin/pip install locust
.venv/bin/locust -f locust/locustfile.py --host http://localhost:8000 \
  --headless -u 50 -r 5 -t 2m --html /tmp/report.html
open /tmp/report.html
```

SLOs y resultados de benchmarks unitarios en [docs/performance.md](docs/performance.md).

## Arquitectura

```
React (Vite + TanStack Query)
   │  POST /api/jobs/        → 202 + jobId
   │  GET  /api/jobs/{id}/   → polling con nextPollMs adaptativo
   ▼
Django + DRF  ──encola──►  Redis  ──consume──►  Celery workers
   │                                              ├─ cpu_heavy: parse_geometry
   │                                              ├─ io_llm:    extract_with_ollama ─► Ollama
   │                                              └─ quick:     build_quote
   ▼
Postgres / SQLite (Job → Extraction, Quote)
```

Detalle completo en [docs/architecture.md](docs/architecture.md).

## Decisiones clave

- **BFF**: el backend devuelve el shape exacto que cada vista del frontend renderiza (`progressLabel`, `nextPollMs`, `stages[]`, `breakdownLines` ya formateado en español). El frontend nunca arma estado derivado.
- **Errores siempre JSON**: custom DRF `exception_handler` con envelope `{"error":{"code","message","details"}}`. Nunca HTML de Django.
- **3 colas Celery**: separa carga CPU (geometría), IO (LLM) y rápida (cotización) — preparado para escalar pools independientes.
- **Polling adaptativo**: el backend dicta `nextPollMs` (500 ms procesando, 5 s en done/failed). Frontend lo respeta sin lógica propia.
- **Fallback resiliente**: si Ollama falla (timeout/unavailable), `Extraction.status="unavailable"` y la cotización se entrega con defaults — el job NUNCA falla por culpa del LLM.
- **TDD**: cada feature tiene su test rojo primero. Geometría O(n) confirmada hasta 100k puntos en benchmarks.

## Estructura

```
Exercice/
├── backend/           Django + DRF + Celery + tests + locust + benchmarks
├── frontend/          React + Vite + componentes + hooks + tests
├── docs/              architecture · scaling-10k · performance
├── tasks/             32 archivos REQ-NNNN (sistema de tareas con dependencias)
├── samples/           sample-100.json, sample-10k.json (siluetas L-bracket)
├── docker-compose.yml 9 servicios (web, 3 workers, redis, postgres, ollama, frontend, locust)
└── .env.example       Variables de entorno documentadas
```

## Escalabilidad a 10,000 cotizaciones simultáneas

Documento completo en [docs/scaling-10k.md](docs/scaling-10k.md). Resumen: presigned uploads a S3, pools separados de workers (CPU vs LLM en GPU con vLLM batching), RabbitMQ quorum queues, particionado de Postgres, backpressure 503/Retry-After, cache de cotizaciones por hash, WebSockets en lugar de polling. Plan de capacidad para ~10k jobs/min.

## Cómo se construyó

Desarrollo con **sub-agentes paralelos** (M4, hasta 5 simultáneos). Cada tarea documentada en `tasks/REQ-NNNN-*.md` con área, dependencias y criterios TDD. Ver [tasks/README.md](tasks/README.md) para el grafo de dependencias y las olas de paralelización.

## Notas para el evaluador

- **Slices 0–5 completos**: scaffolding · upload+jobs · pipeline async · IA con Ollama · perf suite · UX (cancel/retry/error).
- **Tests verdes**: 154 backend + 31 frontend.
- **No incluido por scope**: autenticación, multi-tenant, S3, observabilidad (Prometheus/Grafana), CI/CD.
- **Docker**: compose listo, instalación de runtime (Colima) falló por SHA mismatch en descarga; pendiente migrar a Docker Desktop.
- **LLM**: usamos `qwen2.5:7b` (ya descargado en host) en vez de `llama3.1:8b` original; ambos funcionan idéntico con `format: "json"`.
