"""Pruebas de integración de la API sobre PostgreSQL.

Levanta la misma aplicación WSGI del prototipo pero con el adaptador
PostgreSQL (AGRODECIDE_DB_BACKEND=postgres) y ejerce el contrato HTTP de punta
a punta: registro, login, JWT, autorización por rol y CRUD de sensores y
mediciones, verificando la persistencia directamente contra PostgreSQL.

Requiere PostgreSQL con las migraciones aplicadas (alembic upgrade head) y
accesible vía AGRODECIDE_PG_DSN. El script scripts/db-setup lo prepara.
"""

from contextlib import closing
from io import BytesIO
import json
import os
import secrets
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

try:
    import psycopg
except ImportError:  # psycopg es opcional: sin él estas pruebas se saltan en vez de fallar
    raise unittest.SkipTest("psycopg no está instalado (pip install -r requirements-2.0.txt)")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from agrodecide.__main__ import crear_app  # noqa: E402
from backend import db  # noqa: E402

# Se comprueba una sola vez y con límite de tiempo: sin servidor PostgreSQL el
# módulo se salta en segundos en lugar de quedarse esperando en cada prueba.
try:
    psycopg.connect(db.dsn(), connect_timeout=2).close()
except psycopg.OperationalError as error:
    raise unittest.SkipTest(f"PostgreSQL no disponible: {error}")


class PruebasAPIPostgres(unittest.TestCase):
    def setUp(self):
        try:
            db.connect().close()
        except psycopg.OperationalError as error:
            self.skipTest(f"PostgreSQL no disponible: {error}")
        # El usuario de aplicación no debe tener TRUNCATE. La limpieza de
        # fixtures legacy usa la credencial separada de migraciones.
        cleanup_dsn = (
            os.environ.get("AGRODECIDE_TEST_CLEANUP_DSN")
            or os.environ.get("AGRODECIDE_MIGRATION_DB_URL")
        )
        if not cleanup_dsn:
            raise RuntimeError(
                "Defina AGRODECIDE_TEST_CLEANUP_DSN con el rol agro_migrator "
                "para limpiar el esquema prototipo; no se omiten estas pruebas."
            )
        cleanup_dsn = cleanup_dsn.replace(
            "postgresql+psycopg://", "postgresql://", 1
        )
        with psycopg.connect(cleanup_dsn) as conn, conn.cursor() as cur:
            cur.execute(
                "TRUNCATE prototipo.mediciones, prototipo.sensores, "
                "prototipo.usuarios RESTART IDENTITY CASCADE"
            )

        config = {
            "AGRODECIDE_DB_BACKEND": "postgres",
            "AGRODECIDE_JWT_SECRET": secrets.token_hex(32),
            "AGRODECIDE_CORS_ORIGINS": "http://127.0.0.1:8080",
        }
        with patch.dict(os.environ, config):
            self.app = crear_app()
        self.wsgi = validator(self.app)
        self.agricultor = {"correo": "agricultor@example.invalid", "contrasena": secrets.token_hex(12)}
        self.admin = {"correo": "admin@example.invalid", "contrasena": secrets.token_hex(12)}
        self.app.identidad.registrar(self.admin, "administrador")

    def solicitar(self, metodo, ruta, esperado, datos=None, token=None):
        headers = {}
        if datos is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = "Bearer " + token
        cuerpo = json.dumps(datos).encode() if datos is not None else b""
        url = urlsplit("/api/v1" + ruta)
        env = {
            "REQUEST_METHOD": metodo, "PATH_INFO": url.path, "QUERY_STRING": url.query, "SCRIPT_NAME": "",
            "CONTENT_LENGTH": str(len(cuerpo)), "wsgi.input": BytesIO(cuerpo),
        }
        for clave, valor in headers.items():
            nombre = clave.upper().replace("-", "_")
            env[nombre if nombre == "CONTENT_TYPE" else "HTTP_" + nombre] = valor
        setup_testing_defaults(env)
        respuesta = {}

        def iniciar(estado, encabezados, exc_info=None):
            respuesta.update(estado=int(estado.split()[0]), encabezados=dict(encabezados))

        with closing(self.wsgi(env, iniciar)) as iterable:
            binario = b"".join(iterable)
        self.assertEqual(respuesta["estado"], esperado, binario.decode())
        return (json.loads(binario) if binario else None), respuesta["encabezados"]

    def token(self, credenciales):
        cuerpo, _ = self.solicitar("POST", "/auth/login", 200, credenciales)
        self.assertEqual(cuerpo["token_type"], "Bearer")
        return cuerpo["access_token"]

    # --- Identidad / seguridad ----------------------------------------
    def test_registro_persiste_en_postgres(self):
        self.solicitar("POST", "/auth/registro", 201, self.agricultor)
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT rol FROM prototipo.usuarios WHERE correo=%s", (self.agricultor["correo"],))
            self.assertEqual(cur.fetchone()[0], "agricultor")

    def test_registro_duplicado_409(self):
        self.solicitar("POST", "/auth/registro", 201, self.agricultor)
        self.solicitar("POST", "/auth/registro", 409, self.agricultor)

    def test_login_contrasena_incorrecta_401(self):
        self.solicitar("POST", "/auth/registro", 201, self.agricultor)
        self.solicitar("POST", "/auth/login", 401,
                       {"correo": self.agricultor["correo"], "contrasena": "incorrecta-12345"})

    # --- Autorización por rol -----------------------------------------
    def test_escritura_requiere_token_401(self):
        self.solicitar("POST", "/sensores", 401,
                       {"nombre": "S", "ubicacion": "U", "profundidad_cm": 20})

    def test_agricultor_no_puede_escribir_403(self):
        self.solicitar("POST", "/auth/registro", 201, self.agricultor)
        token = self.token(self.agricultor)
        self.solicitar("POST", "/sensores", 403,
                       {"nombre": "S", "ubicacion": "U", "profundidad_cm": 20}, token=token)

    # --- CRUD de sensores ---------------------------------------------
    def test_crud_sensor(self):
        admin = self.token(self.admin)
        sensor, headers = self.solicitar("POST", "/sensores", 201,
                                         {"nombre": "Lote A", "ubicacion": "Norte", "profundidad_cm": 20}, token=admin)
        sid = sensor["id"]
        self.assertIn("Location", headers)
        # lectura permitida a cualquier autenticado (agricultor)
        self.solicitar("POST", "/auth/registro", 201, self.agricultor)
        agri = self.token(self.agricultor)
        leido, _ = self.solicitar("GET", f"/sensores/{sid}", 200, token=agri)
        self.assertEqual(leido["nombre"], "Lote A")
        # update (admin)
        actualizado, _ = self.solicitar("PUT", f"/sensores/{sid}", 200,
                                        {"nombre": "Lote A2", "ubicacion": "Norte", "profundidad_cm": 25}, token=admin)
        self.assertEqual(actualizado["nombre"], "Lote A2")
        # delete + no encontrado
        self.solicitar("DELETE", f"/sensores/{sid}", 204, token=admin)
        self.solicitar("GET", f"/sensores/{sid}", 404, token=admin)

    def test_sensor_profundidad_invalida_400(self):
        admin = self.token(self.admin)
        self.solicitar("POST", "/sensores", 400,
                       {"nombre": "S", "ubicacion": "U", "profundidad_cm": 5000}, token=admin)

    # --- Mediciones ----------------------------------------------------
    def test_mediciones_y_restricciones(self):
        admin = self.token(self.admin)
        sensor, _ = self.solicitar("POST", "/sensores", 201,
                                   {"nombre": "S", "ubicacion": "U", "profundidad_cm": 20}, token=admin)
        sid = sensor["id"]
        med = {"sensor_id": sid, "instante": "2026-08-22T16:00:00Z", "humedad_pct": 42.5}
        self.solicitar("POST", "/mediciones", 201, med, token=admin)
        # duplicado (mismo sensor + instante)
        self.solicitar("POST", "/mediciones", 409, med, token=admin)
        # sensor inexistente
        self.solicitar("POST", "/mediciones", 404,
                       {"sensor_id": 999999, "instante": "2026-08-22T17:00:00Z", "humedad_pct": 10}, token=admin)
        # no se puede borrar un sensor con mediciones
        self.solicitar("DELETE", f"/sensores/{sid}", 409, token=admin)


if __name__ == "__main__":
    unittest.main()
