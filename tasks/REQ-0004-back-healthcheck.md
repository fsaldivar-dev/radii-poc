# REQ-0004 — Healthcheck `/health/`

**Área:** back  **Slice:** 0  **Estima:** S
**Depende de:** REQ-0002
**Bloquea a:** —

## Objetivo
Endpoint trivial para validar que el stack responde.

## Criterios de aceptación (TDD)
- [ ] Test rojo: `tests/test_health.py::test_health_returns_ok` espera `{"ok": true}` con status 200.
- [ ] Implementación en `quoting/views.py` y ruta en `radii/urls.py`.
- [ ] Test verde.

## Archivos
- `backend/quoting/views.py`, `backend/radii/urls.py`
- `backend/quoting/tests/test_health.py`

## Verificación
```bash
docker-compose exec web pytest quoting/tests/test_health.py -v
```
