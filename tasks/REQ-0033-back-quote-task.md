# REQ-0033 — Task `build_quote` + modelo `Quote`

**Área:** back  **Slice:** 2  **Estima:** M
**Depende de:** REQ-0032, REQ-0010
**Bloquea a:** REQ-0034

## Objetivo
Modelo `Quote` (1:1 con Job) y task que invoca `pricing.compute_quote()` y persiste el resultado.

## Criterios de aceptación (TDD)
- [ ] Test: tras correr la task, `job.quote` existe con `total_price` > 0.
- [ ] Test: `job.stage` pasa a "quoting", `progress` 90→100%, `status="done"`.
- [ ] Test: si no hay `metrics` en payload → falla con mensaje claro.
- [ ] Modelo `Quote` con: unit_price, total_price (Decimal), currency, breakdown (JSONField), lead_time_days.
- [ ] Cola: `quick`.

## Archivos
- `backend/quoting/models.py` (Quote)
- `backend/quoting/tasks.py` (extiende)
- `backend/quoting/tests/test_build_quote_task.py`
