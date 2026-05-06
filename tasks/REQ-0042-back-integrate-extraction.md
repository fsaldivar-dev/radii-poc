# REQ-0042 — Integrar extracción en chain con fallback

**Área:** back  **Slice:** 3  **Estima:** M
**Depende de:** REQ-0041, REQ-0034
**Bloquea a:** REQ-0043, REQ-0044

## Objetivo
Modificar la chain a `parse_geometry → extract_with_ollama → build_quote`, asegurando que el fallo de extracción NO rompa el flujo.

## Criterios de aceptación (TDD)
- [ ] Test e2e eager: pipeline completo, job termina done con quote y extraction.
- [ ] Test: con Ollama mockeado para fallar, job termina done con extraction.status="unavailable" y quote calculada con defaults.
- [ ] Test: si parse falla, ni extract ni build se ejecutan.

## Archivos
- `backend/quoting/tasks.py` (ajusta `build_pipeline`)
- `backend/quoting/tests/test_pipeline_with_extraction.py`
