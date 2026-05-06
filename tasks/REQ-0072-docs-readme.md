# REQ-0072 — README principal

**Área:** docs  **Slice:** 5  **Estima:** S
**Depende de:** todas
**Bloquea a:** —

## Objetivo
README en raíz con: pitch, demo (gif/screenshot), arquitectura resumida, cómo correr, cómo testear, cómo correr perf, próximos pasos.

## Contenido
- Pitch (1 párrafo).
- Quick start: `cp .env.example .env && docker-compose up --build`.
- URLs: frontend :5173, API :8000.
- Demo: subir `samples/sample-100.json`.
- Tests: comando.
- Performance: comando.
- Links a docs/ (architecture, performance, scaling-10k).
- Notas para el entrevistador: qué se hizo, qué se omitió por scope.

## Archivos
- `README.md`
