# REQ-0002 — Bootstrap Django project + app `quoting`

**Área:** back  **Slice:** 0  **Estima:** M
**Depende de:** REQ-0001
**Bloquea a:** REQ-0004, REQ-0005, REQ-0006, REQ-0010

## Objetivo
Inicializar el proyecto Django `radii`, app `quoting`, dependencias base, y completar `backend/Dockerfile`.

## Criterios de aceptación
- [ ] `backend/pyproject.toml` con: django, djangorestframework, celery, redis, psycopg[binary], factory-boy, pytest, pytest-django, pytest-celery, ijson, requests, gunicorn.
- [ ] Proyecto `radii` creado con `settings.py`, `urls.py`, `wsgi.py`, `asgi.py`.
- [ ] App `quoting` registrada en `INSTALLED_APPS`.
- [ ] Settings: postgres desde env, REST_FRAMEWORK config, MEDIA_ROOT=/media.
- [ ] `pytest.ini` o `pyproject.toml` con DJANGO_SETTINGS_MODULE y reuse-db.
- [ ] `backend/Dockerfile` final: gunicorn + colectstatic, comando arranque entry point.
- [ ] `make migrate` o equivalente documentado.

## Archivos
- `backend/pyproject.toml`, `backend/manage.py`, `backend/Dockerfile`
- `backend/radii/{__init__,settings,urls,wsgi,asgi}.py`
- `backend/quoting/{__init__,apps,models,views,urls}.py`

## Verificación
```bash
docker-compose run --rm web python manage.py check
docker-compose run --rm web pytest --collect-only
```

## Notas
- DEBUG configurable, DEBUG_PROPAGATE_EXCEPTIONS=False (ver REQ-0005).
- No incluir Django Admin.
