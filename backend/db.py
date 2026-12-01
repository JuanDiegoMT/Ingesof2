"""Conexión a PostgreSQL para AgroDecide 2.0.

La cadena de conexión se toma de variables de entorno para no quemar
credenciales en el código. Prioridad:

1. AGRODECIDE_PG_DSN  (cadena completa, p. ej. "postgresql://user:pass@host/db")
2. Variables sueltas PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD

En desarrollo, basta con exportar AGRODECIDE_PG_DSN o las PG* antes de correr.
"""

import os

import psycopg


def dsn() -> str:
    """Construye la cadena de conexión desde el entorno."""
    directo = os.environ.get("AGRODECIDE_PG_DSN")
    if directo:
        return directo
    partes = {
        "host": os.environ.get("PGHOST", "localhost"),
        "port": os.environ.get("PGPORT", "5432"),
        "dbname": os.environ.get("PGDATABASE", "agrodecide"),
        "user": os.environ.get("PGUSER", "agro"),
    }
    clave = os.environ.get("PGPASSWORD")
    if clave:
        partes["password"] = clave
    return " ".join(f"{k}={v}" for k, v in partes.items())


def connect(autocommit: bool = False) -> "psycopg.Connection":
    """Abre una conexión a PostgreSQL."""
    return psycopg.connect(dsn(), autocommit=autocommit)
