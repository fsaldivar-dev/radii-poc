# REQ-0012 — `POST /api/jobs/` con BFF response

**Área:** back  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0010, REQ-0011, REQ-0005
**Bloquea a:** REQ-0034

## Objetivo
Endpoint que recibe el JSON, crea Job, encola la chain (placeholder ahora), responde 202 con shape BFF.

## Criterios de aceptación (TDD)
- [ ] Test: `POST /api/jobs/` con JSON válido → 202, response = `{jobId, status:"pending", stage:"queued", progressPct:0, progressLabel:..., stages:[...], nextPollMs:1000, canRetry:false, quote:null, error:null}`.
- [ ] Test: JSON inválido → 400 con envelope de error (REQ-0005).
- [ ] Test: respuesta < 200ms (excluyendo cold start).
- [ ] La task encolada usa el job_id; en este slice puede ser placeholder.

## Archivos
- `backend/quoting/views.py`, `backend/quoting/urls.py`
- `backend/quoting/tests/test_api_create_job.py`

## Notas
- Ver REQ-0014 para el shape BFF exacto.
