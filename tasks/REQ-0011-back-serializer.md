# REQ-0011 — Serializer de validación de `geometria_2d`

**Área:** back  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0010
**Bloquea a:** REQ-0012, REQ-0050

## Objetivo
Validar la estructura mínima del JSON de entrada y rechazar payloads malformados con error JSON claro.

## Criterios de aceptación (TDD)
- [ ] Test: JSON válido con 3+ puntos pasa validación.
- [ ] Test: falta `geometria_2d` → `ValidationError` con `details["geometria_2d"]`.
- [ ] Test: `puntos_silueta` con menos de 3 puntos → error.
- [ ] Test: punto sin `x`/`y` → error específico.
- [ ] Test: `notas_cliente` opcional, omitirlo NO causa error.
- [ ] `JobCreateSerializer` valida y deja el JSON crudo en `job.payload`.

## Archivos
- `backend/quoting/serializers.py`
- `backend/quoting/tests/test_serializers.py`

## Notas
- `unidad`, `estilo_visual`, `patron_rosca` son opcionales (defaults sensatos).
