#!/usr/bin/env bash
# Inicializa PostgreSQL para AgroDecide 2.0: crea la base, aplica las
# migraciones, siembra los 5 granjeros de desarrollo y corre la prueba.
# Uso (Linux/Mac, desde la raíz del repo):  bash scripts/db-setup.sh
set -euo pipefail

export AGRODECIDE_DB_URL="${AGRODECIDE_DB_URL:-postgresql+psycopg://agro@localhost:5432/agrodecide}"
export AGRODECIDE_PG_DSN="${AGRODECIDE_PG_DSN:-host=localhost port=5432 dbname=agrodecide user=agro}"

echo "1) Creando base agrodecide (si no existe)..."
createdb agrodecide 2>/dev/null || true

echo "2) Aplicando migraciones (alembic upgrade head)..."
python -m alembic upgrade head

echo "3) Sembrando 5 granjeros de desarrollo..."
python -m database.seeds.seed_dev_farmers

echo "4) Pruebas de integración (seed + API sobre PostgreSQL)..."
python -m unittest discover -s tests/integracion -v
