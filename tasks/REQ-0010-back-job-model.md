# REQ-0010 — Modelo `Job` + factory

**Área:** back  **Slice:** 1  **Estima:** M
**Depende de:** REQ-0002
**Bloquea a:** REQ-0011, REQ-0012, REQ-0013, REQ-0014, REQ-0031, REQ-0041

## Objetivo
Modelo `Job` con estados, stage, progress, archivo subido y campos de error.

## Criterios de aceptación (TDD)
- [ ] Test: crear Job con factory tiene defaults `status="pending"`, `progress=0`.
- [ ] Test: transición `mark_processing()`, `mark_done()`, `mark_failed(msg)` actualiza campos correctos.
- [ ] Test: `update_stage("parsing", 30)` setea stage y progress.
- [ ] Migración generada y aplicada limpio.

## Modelo
```python
class Job(models.Model):
    STATUS = [("pending","pending"),("processing","processing"),("done","done"),("failed","failed")]
    STAGES = [("queued","queued"),("parsing","parsing"),("ai_extraction","ai_extraction"),("quoting","quoting"),("finished","finished")]
    id = uuid pk
    status, stage, progress (int 0-100)
    file = FileField(upload_to="uploads/")
    payload = JSONField(null=True)  # JSON parseado para acceso rápido
    error_message = TextField(blank=True)
    created_at, updated_at
```

## Archivos
- `backend/quoting/models.py`, migración
- `backend/quoting/factories.py` (factory_boy)
- `backend/quoting/tests/test_job_model.py`

## Verificación
```bash
docker-compose exec web pytest quoting/tests/test_job_model.py -v
```
