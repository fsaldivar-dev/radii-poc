# REQ-0031 — Task Celery `parse_geometry`

**Área:** back  **Slice:** 2  **Estima:** M
**Depende de:** REQ-0030, REQ-0010
**Bloquea a:** REQ-0034

## Objetivo
Task que lee el JSON desde el FileField, calcula métricas con `geometry.py`, persiste en `Job.payload["metrics"]`, actualiza progreso.

## Criterios de aceptación (TDD eager)
- [ ] Test: ejecutar la task con un job → `job.payload["metrics"]` tiene area, perimeter, bbox, segments_count, thread.
- [ ] Test: durante ejecución, `job.stage` pasa a "parsing", `progress` 0→60%.
- [ ] Test: archivo malformado → `job.status="failed"` con mensaje útil, NO levanta excepción al worker.
- [ ] Usar `ijson` para streaming (no cargar todo el JSON en memoria).
- [ ] Cola: `cpu_heavy`.

## Archivos
- `backend/quoting/tasks.py` (extiende)
- `backend/quoting/tests/test_parse_geometry_task.py`
