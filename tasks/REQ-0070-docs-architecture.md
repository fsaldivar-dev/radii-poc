# REQ-0070 — `docs/architecture.md`

**Área:** docs  **Slice:** *  **Estima:** S
**Depende de:** ninguna
**Bloquea a:** —

## Objetivo
Documento explicando la arquitectura del POC: componentes, flujo de datos, decisiones clave.

## Contenido
- Diagrama ASCII del stack.
- Por qué Celery vs alternativas (Dramatiq, RQ, async tasks).
- Por qué polling vs WebSockets para POC.
- Por qué Ollama local en este POC, qué se reemplaza en prod.
- Esquema de las colas y separación CPU/IO/quick.
- Modelo de datos (Job/Extraction/Quote) y por qué 1:1.
- BFF pattern: por qué el backend forma el response del frontend.

## Archivos
- `docs/architecture.md`
