# REQ-0041 — Modelo `Extraction` + task `extract_with_ollama`

**Área:** back  **Slice:** 3  **Estima:** M
**Depende de:** REQ-0040, REQ-0010
**Bloquea a:** REQ-0042

## Objetivo
Modelo que persiste lo extraído por Ollama y task que invoca el cliente.

## Criterios de aceptación (TDD)
- [ ] Test (mock cliente): task crea `Extraction` 1:1 con job poblada con material, tolerance_mm, finish, deadline, urgency.
- [ ] Test: stage "ai_extraction", progress 60→90%.
- [ ] Test: si Ollama falla → guarda `Extraction(status="unavailable", error_message=...)` y NO marca job como failed.
- [ ] Test: si no hay `notas_cliente` → guarda `Extraction(status="skipped")`.
- [ ] Cola: `io_llm`.

## Archivos
- `backend/quoting/models.py` (Extraction)
- `backend/quoting/tasks.py`
- `backend/quoting/tests/test_extraction_task.py`
