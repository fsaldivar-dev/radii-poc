# REQ-0035 — Polling adaptativo desde backend

**Área:** front  **Slice:** 2  **Estima:** S
**Depende de:** REQ-0021, REQ-0014
**Bloquea a:** —

## Objetivo
`useJobPolling` ya consume `nextPollMs` (REQ-0021). Esta tarea verifica end-to-end que polling se acelera/desacelera según stage del backend.

## Criterios de aceptación (TDD)
- [ ] Test integración con MSW (Mock Service Worker): primer GET devuelve `nextPollMs:500`, siguiente `nextPollMs:1000` → hook respeta ambos.
- [ ] Test: cuando llega `done`, no hay más fetches tras delay.
- [ ] Documentar en componente cómo el backend controla la cadencia.

## Archivos
- `frontend/src/hooks/__tests__/useJobPolling.integration.test.tsx`
- (posible) ajuste en `useJobPolling.ts`
