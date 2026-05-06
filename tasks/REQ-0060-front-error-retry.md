# REQ-0060 — UI estados error + retry + cancel

**Área:** front  **Slice:** 5  **Estima:** M
**Depende de:** REQ-0044
**Bloquea a:** —

## Objetivo
Mejorar UX para casos de error y permitir cancelar un job en proceso.

## Criterios de aceptación (TDD)
- [ ] Test: Job failed muestra error.message + botón "Reintentar".
- [ ] Test: click retry hace POST nuevo (mismo payload guardado en estado).
- [ ] Test: Job processing muestra botón "Cancelar".
- [ ] Test: click cancel hace `DELETE /api/jobs/{id}/` y UI vuelve a estado idle.
- [ ] Test: error de red en polling → toast/banner, no crash.

## Archivos
- `frontend/src/components/JobProgress.tsx` (extiende)
- `frontend/src/components/QuoteResultCard.tsx` (extiende para errores)
- `frontend/src/api/jobs.ts` (cancel)
