# REQ-0001 — docker-compose con todos los servicios

**Área:** infra
**Slice:** 0
**Estima:** M
**Depende de:** ninguna
**Bloquea a:** REQ-0002, REQ-0003
**Sub-agente sugerido:** general-purpose

## Objetivo
Crear `docker-compose.yml` en la raíz del proyecto con todos los servicios necesarios: web (Django), workers (3 colas), redis, postgres, ollama, frontend, locust.

## Contexto
Es la infra base del POC. Sin esto ningún otro slice puede ejecutarse en su forma final. El compose debe permitir `docker-compose up --build` y dejar todos los servicios sanos.

## Criterios de aceptación
- [ ] `docker-compose.yml` define los servicios: `web`, `worker_cpu`, `worker_llm`, `worker_quick`, `redis`, `postgres`, `ollama`, `frontend`, `locust`.
- [ ] Volúmenes nombrados: `pg_data`, `ollama_models`, `media_files` (compartido entre web y workers).
- [ ] Red interna `radii_net`.
- [ ] Variables de entorno via `.env.example` documentado.
- [ ] Healthchecks para `postgres`, `redis`, `web`.
- [ ] `worker_cpu` consume cola `cpu_heavy`, `worker_llm` consume `io_llm`, `worker_quick` consume `quick`.
- [ ] Servicio `ollama` expone `:11434` y persiste modelos en volumen.
- [ ] Servicio `locust` opcional (perfil `perf`), no arranca por defecto.
- [ ] Dockerfiles placeholder para `backend/Dockerfile` y `frontend/Dockerfile` (los completarán REQ-0002 y REQ-0003).

## Archivos a crear
- `docker-compose.yml`
- `.env.example`
- `backend/Dockerfile` (placeholder mínimo `FROM python:3.12-slim`)
- `frontend/Dockerfile` (placeholder mínimo `FROM node:20-alpine`)

## Verificación
```bash
docker-compose config        # valida YAML
docker-compose --profile perf config  # valida con locust incluido
```

## Notas
- Usar Postgres 16, Redis 7, Python 3.12, Node 20.
- Imagen Ollama: `ollama/ollama:latest`.
- No bajar el modelo en build; el primer arranque hace `ollama pull llama3.1:8b` desde un script de init.
