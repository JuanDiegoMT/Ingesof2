"""Adaptador de repositorio sobre PostgreSQL.

Implementa la MISMA interfaz que `agrodecide.repositorio.RepositorioSQLite`
(crear_usuario, usuario_por_correo, usuario_por_id, obtener, listar, guardar,
eliminar) para que la API funcione sobre PostgreSQL sin cambiar el dominio ni
los casos de uso (arquitectura hexagonal: mismo puerto, otro adaptador).

Las tablas de compatibilidad viven en el esquema `prototipo` y las crea la
migración Alembic `0002_prototipo_compat` (no este adaptador), para no tener
dos mecanismos creando el mismo DDL.
"""

import psycopg
from psycopg.rows import dict_row

from agrodecide.dominio import ErrorAPI

_TABLAS = {"sensores", "mediciones"}  # lista blanca (evita SQL dinámico abierto)


class RepositorioPostgres:
    columnas = {
        "sensores": ("nombre", "ubicacion", "profundidad_cm"),
        "mediciones": ("sensor_id", "instante", "humedad_pct"),
    }

    def __init__(self, dsn: str):
        self.dsn = dsn

    def _conn(self):
        # psycopg confirma (commit) al salir sin error y revierte si hay excepción.
        return psycopg.connect(self.dsn)

    @staticmethod
    def _tabla(tabla: str) -> str:
        if tabla not in _TABLAS:
            raise ErrorAPI(404, "no_encontrado", "El recurso solicitado no existe.")
        return f"prototipo.{tabla}"

    # --- Identidad -----------------------------------------------------
    def crear_usuario(self, correo, hash_guardado, rol):
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO prototipo.usuarios(correo,hash,rol) VALUES(%s,%s,%s) RETURNING id",
                    (correo, hash_guardado, rol),
                )
                return {"id": cur.fetchone()[0], "correo": correo, "rol": rol}
        except psycopg.errors.UniqueViolation:
            raise ErrorAPI(409, "correo_duplicado", "El correo ya está registrado.") from None

    def usuario_por_correo(self, correo):
        with self._conn() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id,correo,hash,rol FROM prototipo.usuarios WHERE correo=%s", (correo,))
            return cur.fetchone()

    def usuario_por_id(self, id_usuario):
        with self._conn() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id,correo,rol FROM prototipo.usuarios WHERE id=%s", (id_usuario,))
            return cur.fetchone()

    # --- Catálogo (sensores / mediciones) ------------------------------
    def obtener(self, tabla, identificador):
        with self._conn() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SELECT * FROM {self._tabla(tabla)} WHERE id=%s", (identificador,))
            fila = cur.fetchone()
            if fila is None:
                raise ErrorAPI(404, "no_encontrado", "El recurso solicitado no existe.")
            return fila

    def listar(self, tabla, limite, desplazamiento, sensor_id=None):
        relacion = self._tabla(tabla)
        with self._conn() as conn, conn.cursor(row_factory=dict_row) as cur:
            if sensor_id is not None:
                cur.execute(
                    f"SELECT * FROM {relacion} WHERE sensor_id=%s ORDER BY id LIMIT %s OFFSET %s",
                    (sensor_id, limite, desplazamiento),
                )
            else:
                cur.execute(
                    f"SELECT * FROM {relacion} ORDER BY id LIMIT %s OFFSET %s",
                    (limite, desplazamiento),
                )
            return cur.fetchall()

    def guardar(self, tabla, recurso, identificador=None):
        relacion = self._tabla(tabla)
        columnas = self.columnas[tabla]
        valores = tuple(getattr(recurso, columna) for columna in columnas)
        try:
            with self._conn() as conn, conn.cursor() as cur:
                if identificador is None:
                    nombres = ",".join(columnas)
                    marcadores = ",".join("%s" for _ in columnas)
                    cur.execute(
                        f"INSERT INTO {relacion}({nombres}) VALUES({marcadores}) RETURNING id",
                        valores,
                    )
                    identificador = cur.fetchone()[0]
                else:
                    asignaciones = ",".join(f"{columna}=%s" for columna in columnas)
                    cur.execute(
                        f"UPDATE {relacion} SET {asignaciones} WHERE id=%s",
                        (*valores, identificador),
                    )
                    if not cur.rowcount:
                        raise ErrorAPI(404, "no_encontrado", "El recurso solicitado no existe.")
                return {"id": identificador, **dict(zip(columnas, valores))}
        except psycopg.errors.ForeignKeyViolation:
            raise ErrorAPI(404, "sensor_inexistente", "El sensor referenciado no existe.") from None
        except psycopg.errors.UniqueViolation:
            raise ErrorAPI(409, "instante_duplicado", "Ya existe una medición del sensor en ese instante.") from None

    
    def eliminar(self, tabla, identificador):
        relacion = self._tabla(tabla)
        try:
            with self._conn() as conn, conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {relacion} WHERE id=%s",
                    (identificador,)
                )
                if not cur.rowcount:
                    raise ErrorAPI(
                        404,
                        "no_encontrado",
                        "El recurso solicitado no existe."
                    )
        except (
            psycopg.errors.RestrictViolation,
            psycopg.errors.ForeignKeyViolation
        ):
            raise ErrorAPI(
                409,
                "sensor_con_mediciones",
                "El sensor conserva mediciones asociadas."
            ) from None
