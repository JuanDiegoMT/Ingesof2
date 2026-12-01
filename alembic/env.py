"""Entorno de Alembic para AgroDecide 2.0.

La URL de conexión se toma del entorno para no quemar credenciales:
  - AGRODECIDE_DB_URL  (URL SQLAlchemy completa), o
  - variables PGUSER/PGPASSWORD/PGHOST/PGPORT/PGDATABASE.
"""

import os
import urllib.parse
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

config = context.config


def _url() -> str:
    url = os.environ.get("AGRODECIDE_DB_URL")
    if url:
        return url
    user = os.environ.get("PGUSER", "agro")
    pw = os.environ.get("PGPASSWORD", "")
    host = os.environ.get("PGHOST", "localhost")
    port = os.environ.get("PGPORT", "5432")
    dbname = os.environ.get("PGDATABASE", "agrodecide")
    auth = user + (f":{urllib.parse.quote(pw)}" if pw else "")
    return f"postgresql+psycopg://{auth}@{host}:{port}/{dbname}"


config.set_main_option("sqlalchemy.url", _url())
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
