# REQ-0061 — Endpoint cancel + revoke Celery

**Área:** back  **Slice:** 5  **Estima:** S
**Depende de:** REQ-0034
**Bloquea a:** —

## Objetivo
`DELETE /api/jobs/{id}/` revoca la chain Celery y marca el job como cancelled.

## Criterios de aceptación (TDD)
- [ ] Test: DELETE en job pending → revoke called, job.status="cancelled".
- [ ] Test: DELETE en job done → 409 con mensaje.
- [ ] Test: DELETE en job inexistente → 404 JSON.
- [ ] Modelo Job: agregar status "cancelled".

## Archivos
- `backend/quoting/views.py`, `backend/quoting/models.py`
- `backend/quoting/tests/test_cancel.py`
