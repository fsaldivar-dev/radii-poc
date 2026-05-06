# REQ-0040 — Cliente Ollama

**Área:** back  **Slice:** 3  **Estima:** M
**Depende de:** REQ-0006
**Bloquea a:** REQ-0041

## Objetivo
Cliente HTTP delgado para Ollama (`/api/generate` con `format:"json"`), con timeout configurable, retry con backoff.

## Criterios de aceptación (TDD)
- [ ] Test (mock requests): `extract_requirements(notas)` envía prompt con `format:"json"` y modelo `llama3.1:8b`.
- [ ] Test: parsea respuesta JSON y retorna dict con keys: material, tolerance_mm, finish, deadline, urgency.
- [ ] Test: timeout → levanta `OllamaTimeout`.
- [ ] Test: respuesta no-JSON → levanta `OllamaInvalidResponse` con raw incluido.
- [ ] Configuración via env: `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_TIMEOUT`.

## Archivos
- `backend/quoting/services/ollama_client.py`
- `backend/quoting/tests/test_ollama_client.py`

## Prompt sugerido
"Extrae del siguiente comentario en español: material (string), tolerance_mm (float o null), finish (string o null), deadline (ISO date o null), urgency (low|normal|high). Responde SOLO JSON. Texto: <notas>"
