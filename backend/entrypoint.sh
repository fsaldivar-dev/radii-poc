#!/bin/sh
set -e

# Wait for Postgres if DATABASE_URL points at one.
if [ -n "${POSTGRES_HOST}" ]; then
    echo "[entrypoint] waiting for Postgres at ${POSTGRES_HOST}:${POSTGRES_PORT:-5432}..."
    python - <<'PY'
import os, socket, time, sys
host = os.environ.get("POSTGRES_HOST", "postgres")
port = int(os.environ.get("POSTGRES_PORT", "5432"))
deadline = time.time() + 60
while time.time() < deadline:
    try:
        with socket.create_connection((host, port), timeout=2):
            print(f"[entrypoint] postgres reachable at {host}:{port}")
            sys.exit(0)
    except OSError:
        time.sleep(1)
print("[entrypoint] postgres did not become reachable in 60s", file=sys.stderr)
sys.exit(1)
PY
fi

# Migrations + static (skip collectstatic in dev/eager test mode).
echo "[entrypoint] running migrations..."
python manage.py migrate --noinput

if [ "${DJANGO_COLLECTSTATIC:-1}" = "1" ]; then
    echo "[entrypoint] collecting static..."
    python manage.py collectstatic --noinput || true
fi

exec "$@"
