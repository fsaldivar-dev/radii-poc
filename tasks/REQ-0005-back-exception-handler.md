# REQ-0005 — Custom DRF exception handler (envelope JSON)

**Área:** back  **Slice:** 0  **Estima:** M
**Depende de:** REQ-0002
**Bloquea a:** REQ-0012

## Objetivo
Garantizar que TODA respuesta de error sea JSON con envelope consistente, nunca HTML de Django.

## Criterios de aceptación (TDD)
- [ ] Test: `ValidationError` → 400 con `{"error": {"code": "ValidationError", "message": ..., "details": ...}}`.
- [ ] Test: 404 (`/api/no-existe/`) → JSON `{"error": {"code": "not_found", ...}}`, no HTML.
- [ ] Test: vista que lanza `Exception()` → 500 JSON, no traceback HTML.
- [ ] `quoting/exception_handler.py` con `api_exception_handler`.
- [ ] `settings.REST_FRAMEWORK['EXCEPTION_HANDLER']` configurado.
- [ ] `radii/urls.py` define `handler400/404/500` que devuelven JSON.
- [ ] `DEBUG_PROPAGATE_EXCEPTIONS=False`.

## Archivos
- `backend/quoting/exception_handler.py`
- `backend/quoting/tests/test_exception_handler.py`

## Verificación
```bash
docker-compose exec web pytest quoting/tests/test_exception_handler.py -v
```
