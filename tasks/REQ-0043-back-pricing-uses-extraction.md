# REQ-0043 — Pricing usa extracción

**Área:** back  **Slice:** 3  **Estima:** S
**Depende de:** REQ-0042, REQ-0032
**Bloquea a:** —

## Objetivo
Que `build_quote` pase `extraction` a `pricing.compute_quote()` para enriquecer el cálculo.

## Criterios de aceptación (TDD)
- [ ] Test: job con extraction aluminio_6061 → quote distinta a job con extraction acero.
- [ ] Test: job con extraction.status="unavailable" → quote usa defaults, NO falla.
- [ ] Test: breakdown incluye línea "Material: aluminio 6061" cuando aplica.

## Archivos
- `backend/quoting/tasks.py` (ajuste `build_quote`)
- `backend/quoting/tests/test_pricing_with_extraction.py`
