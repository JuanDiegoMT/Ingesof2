# Inicializa PostgreSQL para AgroDecide 2.0: crea la base, aplica las
# migraciones, siembra los 5 granjeros de desarrollo y corre la prueba.
# Uso (Windows PowerShell, desde la raiz del repo):  ./scripts/db-setup.ps1
$ErrorActionPreference = "Stop"

if (-not $env:AGRODECIDE_DB_URL) { $env:AGRODECIDE_DB_URL = "postgresql+psycopg://agro@localhost:5432/agrodecide" }
if (-not $env:AGRODECIDE_PG_DSN) { $env:AGRODECIDE_PG_DSN = "host=localhost port=5432 dbname=agrodecide user=agro" }

Write-Host "1) Creando base agrodecide (si no existe)..."
createdb agrodecide 2>$null

Write-Host "2) Aplicando migraciones (alembic upgrade head)..."
python -m alembic upgrade head

Write-Host "3) Sembrando 5 granjeros de desarrollo..."
python -m database.seeds.seed_dev_farmers

Write-Host "4) Pruebas de integracion (seed + API sobre PostgreSQL)..."
python -m unittest discover -s tests/integracion -v
