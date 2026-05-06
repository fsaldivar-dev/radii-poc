# REQ-0006 — Celery + Redis config + eager mode

**Área:** back  **Slice:** 0  **Estima:** M
**Depende de:** REQ-0002
**Bloquea a:** REQ-0030, REQ-0031, REQ-0032, REQ-0033, REQ-0040, REQ-0041

## Objetivo
Configurar Celery con 3 colas (`cpu_heavy`, `io_llm`, `quick`), broker/backend Redis, y modo eager para tests.

## Criterios de aceptación (TDD)
- [ ] Test: `from radii.celery import app` no falla; `app.conf.task_routes` mapea las 3 colas.
- [ ] Test con `CELERY_TASK_ALWAYS_EAGER=True`: una task dummy `add(2,3)` retorna 5 sincrónicamente.
- [ ] `radii/celery.py` con app autodescubriendo tasks de apps.
- [ ] Settings con `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` desde env.
- [ ] `quoting/tasks.py` con task placeholder `add` para validar wiring.

## Archivos
- `backend/radii/celery.py`, `backend/radii/__init__.py` (importa app)
- `backend/quoting/tasks.py`
- `backend/quoting/tests/test_celery.py`

## Verificación
```bash
docker-compose exec web pytest quoting/tests/test_celery.py -v
docker-compose exec worker_cpu celery -A radii inspect ping
```
