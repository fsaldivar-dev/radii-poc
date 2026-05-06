# REQ-0020 — `FileUploader` componente + test

**Área:** front  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0003
**Bloquea a:** —

## Objetivo
Componente que acepta drag&drop o file picker de un JSON, lo envía a `POST /api/jobs/`, devuelve el `jobId` al padre via callback.

## Criterios de aceptación (TDD con Vitest+RTL)
- [ ] Test: render muestra "Arrastra tu archivo JSON aquí".
- [ ] Test: seleccionar archivo dispara fetch (mockeado) a `/api/jobs/`.
- [ ] Test: respuesta 202 → llama `onJobCreated(jobId)`.
- [ ] Test: respuesta de error → muestra mensaje extraído del envelope `{error.message}`.
- [ ] Estado loading mientras sube.
- [ ] Validación cliente: solo `.json`, tamaño máx documentado.

## Archivos
- `frontend/src/components/FileUploader.tsx`
- `frontend/src/components/__tests__/FileUploader.test.tsx`
- `frontend/src/api/jobs.ts` (función `createJob`)
