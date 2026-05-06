# REQ-0034 — Chain Celery + dispatch desde view

**Área:** back  **Slice:** 2  **Estima:** M
**Depende de:** REQ-0031, REQ-0033, REQ-0012
**Bloquea a:** REQ-0042, REQ-0061

## Objetivo
Encadenar las tasks (`parse_geometry → build_quote`) y disparar la chain desde el endpoint de creación.

## Criterios de aceptación (TDD)
- [ ] Test eager: `POST /api/jobs/` → al final job está `done` con quote.
- [ ] Test: si parse falla, build_quote NO corre, job está `failed`.
- [ ] La chain se construye con `celery.chain(...)`.
- [ ] El endpoint NO bloquea: en modo no-eager devuelve 202 inmediatamente.

## Archivos
- `backend/quoting/tasks.py` (función `build_pipeline(job_id)`)
- `backend/quoting/views.py` (dispatch)
- `backend/quoting/tests/test_pipeline_e2e.py`
