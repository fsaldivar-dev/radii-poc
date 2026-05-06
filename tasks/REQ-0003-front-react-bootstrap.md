# REQ-0003 — Bootstrap React + Vite + TanStack Query

**Área:** front  **Slice:** 0  **Estima:** M
**Depende de:** REQ-0001
**Bloquea a:** REQ-0020, REQ-0021, REQ-0022

## Objetivo
Crear app React con Vite, TypeScript, TanStack Query, Vitest + React Testing Library. Completar `frontend/Dockerfile`.

## Criterios de aceptación
- [ ] `frontend/package.json` con: react, react-dom, @tanstack/react-query, axios, vite, typescript, vitest, @testing-library/react, @testing-library/jest-dom.
- [ ] `vite.config.ts` con proxy a `/api` → `http://web:8000`.
- [ ] `src/main.tsx`, `src/App.tsx`, `src/api/client.ts` (axios instance).
- [ ] QueryClientProvider configurado.
- [ ] Vitest configurado, un test trivial (`App renders`) verde.
- [ ] `frontend/Dockerfile` corre `npm run dev -- --host` para modo POC.

## Archivos
- `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/Dockerfile`
- `frontend/src/{main,App}.tsx`, `frontend/src/api/client.ts`
- `frontend/src/__tests__/App.test.tsx`

## Verificación
```bash
docker-compose run --rm frontend npm test -- --run
```
