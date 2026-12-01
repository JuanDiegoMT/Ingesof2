"""baseline: esquema relacional completo de AgroDecide 2.0

Aplica el esquema desde los archivos SQL de database/ (única fuente de verdad),
de modo que `alembic upgrade head` inicializa una base vacía automáticamente.
Los cambios posteriores van como nuevas revisiones de Alembic.

Revision ID: 0001_baseline
Revises:
"""

import os

from alembic import op

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

ARCHIVOS = [
    "schema.sql",
    "indexes.sql",
    "constraints.sql",
    "views.sql",
    os.path.join("seeds", "reference_data.sql"),
]

ESQUEMAS = [
    "iam", "farm", "crop", "monitor", "env", "iot",
    "calib", "ops", "fin", "inv", "ai", "sync", "dq",
]


def _dir_database() -> str:
    # alembic/versions/0001_baseline.py -> raíz del repo -> database/
    return os.path.join(os.path.dirname(__file__), "..", "..", "database")


def _sql(nombre: str) -> str:
    ruta = os.path.join(_dir_database(), nombre)
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    # Alembic ya envuelve la migración en una transacción; se quitan los
    # BEGIN;/COMMIT; propios de cada archivo para no cerrarla antes de tiempo.
    lineas = [ln for ln in texto.splitlines() if ln.strip().upper() not in ("BEGIN;", "COMMIT;")]
    return "\n".join(lineas)


def upgrade() -> None:
    for nombre in ARCHIVOS:
        op.execute(_sql(nombre))


def downgrade() -> None:
    for esquema in ESQUEMAS:
        op.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
