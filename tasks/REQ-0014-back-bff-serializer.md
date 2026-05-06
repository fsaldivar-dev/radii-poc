# REQ-0014 — `bff.py`: serializador BFF

**Área:** back  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0010
**Bloquea a:** REQ-0012, REQ-0013

## Objetivo
Función pura `serialize_job_for_ui(job) -> dict` que arma TODA la forma del response. Centraliza la lógica BFF, fácil de testear sin HTTP.

## Criterios de aceptación (TDD)
- [ ] Test: cada estado de Job produce el dict esperado snapshot-tested.
- [ ] Test: stages siempre array de 3 elementos con `key`, `label`, `state` ∈ {pending, active, done, failed}.
- [ ] Test: cuando job.quote existe, `quote.totalPrice` es string formateado `"$1,234.56 USD"`.
- [ ] Test: cuando extraction existe, payload incluye `extraction` con material, tolerancia, etc.
- [ ] Sin import de DRF — funciones puras.

## Archivos
- `backend/quoting/bff.py`
- `backend/quoting/tests/test_bff.py`

## Notas
- Stages: `parsing`, `ai_extraction`, `quoting`. Labels en español.
- `progressLabel` mapeado por stage.
