# REQ-0030 — `geometry.py` (shoelace, perímetro, bbox)

**Área:** back  **Slice:** 2  **Estima:** M
**Depende de:** REQ-0006
**Bloquea a:** REQ-0031, REQ-0052

## Objetivo
Servicio puro (sin Django) que calcula métricas geométricas desde la lista de puntos.

## Criterios de aceptación (TDD)
- [ ] Test: `polygon_area([(0,0),(4,0),(4,3),(0,3)]) == 12` (rectángulo).
- [ ] Test: `polygon_area` con polígono cóncavo (silueta del ejemplo) > 0.
- [ ] Test: `bounding_box` devuelve `{min_x, min_y, max_x, max_y, width, height}`.
- [ ] Test: `perimeter` correcto para rectángulo.
- [ ] Test: `count_segments(payload)` cuenta segmentos únicos por nombre.
- [ ] Test: `detect_thread(patron_rosca)` devuelve dict con `has_thread`, `density`.
- [ ] Performance: 100k puntos en < 500ms (medido con time.perf_counter).

## Archivos
- `backend/quoting/services/geometry.py`
- `backend/quoting/tests/test_geometry.py`

## Notas
- Usar fórmula shoelace iterativa, no numpy (mantener deps mínimas).
- Stream-friendly: aceptar generador de puntos.
