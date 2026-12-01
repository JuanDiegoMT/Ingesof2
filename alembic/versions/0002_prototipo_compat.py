"""prototipo_compat: tablas del prototipo sobre PostgreSQL

Crea el esquema `prototipo` con usuarios/sensores/mediciones, equivalentes a
las de SQLite (mismas restricciones), para que la API del prototipo funcione
sobre PostgreSQL mientras se construyen los endpoints de la 2.0.

Revision ID: 0002_prototipo_compat
Revises: 0001_baseline
"""

from alembic import op

revision = "0002_prototipo_compat"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE SCHEMA IF NOT EXISTS prototipo;

        CREATE TABLE prototipo.usuarios (
            id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            correo TEXT NOT NULL UNIQUE,
            hash   TEXT NOT NULL,
            rol    TEXT NOT NULL CHECK (rol IN ('agricultor','administrador'))
        );

        CREATE TABLE prototipo.sensores (
            id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            nombre         TEXT NOT NULL,
            ubicacion      TEXT NOT NULL,
            profundidad_cm DOUBLE PRECISION NOT NULL CHECK (profundidad_cm BETWEEN 0.1 AND 1000)
        );

        CREATE TABLE prototipo.mediciones (
            id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            sensor_id   BIGINT NOT NULL REFERENCES prototipo.sensores(id) ON DELETE RESTRICT,
            instante    TEXT NOT NULL,
            humedad_pct DOUBLE PRECISION NOT NULL CHECK (humedad_pct BETWEEN 0 AND 100),
            UNIQUE (sensor_id, instante)
        );
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS prototipo CASCADE")
