# REQ-0052 — Benchmarks pytest-benchmark para geometry

**Área:** perf  **Slice:** 4  **Estima:** S
**Depende de:** REQ-0030
**Bloquea a:** REQ-0053

## Objetivo
Verificar que `geometry.py` escala lineal con número de puntos.

## Criterios de aceptación
- [ ] Benchmark `polygon_area` para n ∈ {100, 1k, 10k, 100k}.
- [ ] Benchmark `bounding_box`, `perimeter`, `count_segments`.
- [ ] `pytest-benchmark` reporta tiempos; check de regresión en CI futuro.

## Archivos
- `backend/quoting/tests/test_geometry_bench.py`
