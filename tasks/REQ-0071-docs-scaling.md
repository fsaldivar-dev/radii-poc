# REQ-0071 — `docs/scaling-10k.md`

**Área:** docs  **Slice:** *  **Estima:** S
**Depende de:** ninguna
**Bloquea a:** —

## Objetivo
Responder al criterio del epic: cómo escalar a 10,000 cotizaciones simultáneas.

## Contenido (cubrir cada punto)
1. Upload directo a S3 con presigned URLs (Django solo metadata).
2. Pools separados de workers (CPU vs LLM con GPU).
3. Reemplazo de Ollama por vLLM/TGI con batching, o API gestionada (Claude).
4. Cluster Redis o RabbitMQ para colas.
5. Postgres: read replicas, particionado de Job por fecha.
6. Backpressure: 503 + Retry-After cuando profundidad de cola > umbral.
7. Cache de cotizaciones por hash del JSON normalizado.
8. WebSockets (Channels) en vez de polling con 10k jobs activos.
9. Observabilidad: Prometheus + Grafana, métricas de Celery.
10. Idempotencia: jobs con `idempotency_key`.
11. Plan de capacidad: cuántos workers/cores para 10k jobs/min.

## Archivos
- `docs/scaling-10k.md`
