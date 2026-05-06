# REQ-0022 — `JobProgress` multi-stage

**Área:** front  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0021
**Bloquea a:** REQ-0044

## Objetivo
Componente que recibe el response BFF y renderiza barra de progreso multi-stage.

## Criterios de aceptación (TDD)
- [ ] Test: renderiza los 3 stages con sus labels.
- [ ] Test: stage activo se muestra con `aria-current="step"`.
- [ ] Test: stage done con icono check.
- [ ] Test: barra de progreso con `progressPct` correcto.
- [ ] Test: estado "failed" muestra error y botón retry.

## Archivos
- `frontend/src/components/JobProgress.tsx`
- `frontend/src/components/__tests__/JobProgress.test.tsx`
