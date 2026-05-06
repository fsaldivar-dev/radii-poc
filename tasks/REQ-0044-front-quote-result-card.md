# REQ-0044 — `QuoteResultCard` UI

**Área:** front  **Slice:** 3  **Estima:** M
**Depende de:** REQ-0042, REQ-0022
**Bloquea a:** REQ-0060

## Objetivo
Tarjeta que renderiza el bloque `quote` + `extraction` del response BFF cuando el job está `done`.

## Criterios de aceptación (TDD)
- [ ] Test: render con `quote` mock muestra total, breakdown lines, lead time.
- [ ] Test: render con `extraction.status="unavailable"` muestra banner "IA no disponible, cotización con valores por defecto".
- [ ] Test: render con `extraction` válida muestra material, tolerancia, deadline, urgencia.
- [ ] Estilos básicos (no librería de UI; CSS mínimo).

## Archivos
- `frontend/src/components/QuoteResultCard.tsx`
- `frontend/src/components/__tests__/QuoteResultCard.test.tsx`
