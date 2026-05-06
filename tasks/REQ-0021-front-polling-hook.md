# REQ-0021 — Hook `useJobPolling` con TanStack Query

**Área:** front  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0003
**Bloquea a:** REQ-0022, REQ-0035

## Objetivo
Hook `useJobPolling(jobId)` que hace polling a `GET /api/jobs/{id}/` y se detiene cuando `status` ∈ {done, failed}.

## Criterios de aceptación (TDD)
- [ ] Test: con jobId null → query disabled.
- [ ] Test: con jobId → query activa, `refetchInterval` toma `data.nextPollMs`.
- [ ] Test: cuando `data.status === "done"` → `refetchInterval=false` (deja de hacer polling).
- [ ] Test: error de red → expone `error` con mensaje.

## Archivos
- `frontend/src/hooks/useJobPolling.ts`
- `frontend/src/hooks/__tests__/useJobPolling.test.tsx`
- `frontend/src/api/jobs.ts` (extiende con `getJob`)
