#!/usr/bin/env bash
# Arranque del contenedor de la API: aplica migraciones, siembra los granjeros
# de desarrollo y levanta el servidor. La base de datos ya está disponible
# porque Compose espera su healthcheck (depends_on: service_healthy).
set -euo pipefail

echo "[entrypoint] Aplicando migraciones (alembic upgrade head)..."
python -m alembic upgrade head

echo "[entrypoint] Sembrando granjeros y consultor de desarrollo (idempotente)..."
python -m database.seeds.seed_dev_farmers

echo "[entrypoint] Iniciando API en 0.0.0.0:${PORT:-8001}..."
exec python docker/serve.py
