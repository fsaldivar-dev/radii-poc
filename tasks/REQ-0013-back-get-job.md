# REQ-0013 — `GET /api/jobs/{id}/` BFF

**Área:** back  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0010
**Bloquea a:** REQ-0035

## Objetivo
Endpoint para polling del frontend; devuelve el shape BFF completo según el estado actual.

## Criterios de aceptación (TDD)
- [ ] Test: Job pendiente → response con `status:"pending"`, `stages` con primer stage activo.
- [ ] Test: Job en stage "parsing" 60% → `progressPct:60`, `stages[0].state="active"`, `progressLabel="Procesando geometría"`.
- [ ] Test: Job done → `status:"done"`, `quote` poblado con datos formateados.
- [ ] Test: Job failed → `status:"failed"`, `error.message`, `canRetry:true`.
- [ ] Test: id inexistente → 404 JSON.
- [ ] `nextPollMs` adaptativo: 500ms si processing, 5000ms si done/failed.

## Archivos
- `backend/quoting/views.py` (extiende), `backend/quoting/urls.py`
- `backend/quoting/tests/test_api_get_job.py`
