# REQ-0051 — Locustfile escenarios chico/medio/grande

**Área:** perf  **Slice:** 4  **Estima:** M
**Depende de:** REQ-0034, REQ-0050
**Bloquea a:** REQ-0053

## Objetivo
Suite de carga que prueba upload + polling con 3 tamaños de payload.

## Criterios de aceptación
- [ ] `locustfile.py` con `HttpUser` que: 1) genera JSON con N puntos, 2) hace POST, 3) hace polling cada 1s hasta done o timeout 60s.
- [ ] 3 user classes: `SmallUser` (100 pts), `MediumUser` (10k), `LargeUser` (100k) con weights configurables.
- [ ] Tasks etiquetadas para ver métricas separadas.
- [ ] Documentar comando: `locust -f locust/locustfile.py --headless -u 50 -r 5 -t 2m --html report.html --host http://web:8000`.

## Archivos
- `backend/locust/locustfile.py`
- `backend/locust/Dockerfile` (si distinto del backend)
