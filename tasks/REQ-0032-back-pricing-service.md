# REQ-0032 — `pricing.py` fórmula determinista

**Área:** back  **Slice:** 2  **Estima:** M
**Depende de:** REQ-0006
**Bloquea a:** REQ-0033, REQ-0043

## Objetivo
Servicio puro que computa cotización a partir de métricas geométricas y (opcionalmente) extracción del LLM.

## Criterios de aceptación (TDD)
- [ ] Test: cotización base solo con métricas → dict `{material_cost, machining_cost, features_cost, setup_cost, total, currency, lead_time_days, breakdown_lines}`.
- [ ] Test: misma entrada → misma salida (determinista).
- [ ] Test: con extracción aluminio 6061 → `material_cost` mayor que default (acero base).
- [ ] Test: con tolerancia ±0.05 → `machining_cost` con factor de precisión aplicado.
- [ ] Test: thread detectada → `features_cost` incluye costo de roscado.
- [ ] Cotización se entrega con o sin extracción (fallback graceful).

## Archivos
- `backend/quoting/services/pricing.py`
- `backend/quoting/tests/test_pricing.py`

## Notas
- Tabla de materiales como constante (steel, aluminum_6061, brass).
- Documentar la fórmula en docstring del módulo.
