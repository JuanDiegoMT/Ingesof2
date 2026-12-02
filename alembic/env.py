"""Entorno de Alembic para AgroDecide 2.0.

Alembic requiere una credencial explícita y separada:
  - AGRODECIDE_MIGRATION_DB_URL (URL SQLAlchemy del rol agro_migrator).

No se reutiliza PGUSER/PGPASSWORD ni el DSN del backend, para impedir que
una migración se ejecute accidentalmente con el rol de aplicación agro.
"""

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

config = context.config


def _url() -> str:
    url = os.environ.get("AGRODECIDE_MIGRATION_DB_URL")
    if not url:
        raise RuntimeError(
            "Defina AGRODECIDE_MIGRATION_DB_URL con la conexión del rol agro_migrator. "
            "Alembic no reutiliza las credenciales del usuario de aplicación."
        )
    if not url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise RuntimeError(
            "AGRODECIDE_MIGRATION_DB_URL debe usar postgresql:// o postgresql+psycopg://."
        )
    return url


config.set_main_option("sqlalchemy.url", _url().replace("%", "%%"))
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name)
    except Exception:
        pass


def run_migrations_offline() -> None:
    context.configure(url=_url(), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
