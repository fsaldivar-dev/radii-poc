# REQ-0050 — Generador de JSONs de prueba

**Área:** test  **Slice:** 4  **Estima:** S
**Depende de:** REQ-0011
**Bloquea a:** REQ-0051

## Objetivo
Utilidad que genera JSONs sintéticos válidos con N puntos de silueta, para benchmarks y locust.

## Criterios de aceptación (TDD)
- [ ] Test: `generate(n=100)` produce JSON con 100 puntos válidos contra el serializer.
- [ ] Test: `generate(n=100_000)` corre en < 1s.
- [ ] CLI: `python -m quoting.tests.fixtures.json_generator --n 10000 -o sample.json`.
- [ ] Genera siluetas pseudo-realistas (polígono cerrado).

## Archivos
- `backend/quoting/tests/fixtures/json_generator.py`
- `backend/quoting/tests/fixtures/__init__.py`
- `backend/quoting/tests/test_json_generator.py`
