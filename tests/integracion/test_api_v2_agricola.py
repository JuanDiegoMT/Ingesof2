"""Pruebas HTTP de lectura y aislamiento para AgroDecide API v2.

No modifican datos: usan login real y consultan fincas/parcelas existentes.
"""
import io
import json
import os
import sys
import unittest
from wsgiref.util import setup_testing_defaults

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from backend import db  # noqa: E402
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402, E501
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasAPIAgricolaV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret = os.environ.get("AGRODECIDE_JWT_SECRET", "")
        if len(secret.encode("utf-8")) < 32:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET (mínimo 32 bytes).")
        cls.password = os.environ.get("AGRODECIDE_DEV_PASSWORD", "")
        if not cls.password:
            raise unittest.SkipTest("Defina AGRODECIDE_DEV_PASSWORD con la clave usada por el seed.")
        cls.database_dsn = db.dsn()
        cls.identity = IdentidadAgricola(
            cls.database_dsn, crear_hash_argon2(), TokensAgricolas(secret)
        )
        cls.app = ControladorAgricolaHTTP(cls.identity, cls.database_dsn)
        try:
            with db.connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT u.username, u.email, f.farm_id
                    FROM iam.users u
                    JOIN farm.farm_members fm ON fm.user_id = u.user_id
                    JOIN farm.farms f ON f.farm_id = fm.farm_id
                    WHERE u.username IN ('farmer01', 'farmer02')
                    ORDER BY u.username
                    """
                )
                cls.farmers = cur.fetchall()
        except Exception as error:
            raise unittest.SkipTest(f"No se pudo consultar el seed agrícola: {error}") from error
        if len(cls.farmers) != 2:
            raise unittest.SkipTest("Se requieren farmer01 y farmer02 con fincas.")

    def request(self, method, path, token=None, body=None):
        env = {}
        setup_testing_defaults(env)
        payload = b"" if body is None else json.dumps(body).encode("utf-8")
        env.update({
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_LENGTH": str(len(payload)),
            "CONTENT_TYPE": "application/json" if body is not None else "",
            "wsgi.input": io.BytesIO(payload),
        })
        if token:
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        captured = {}

        def start_response(status, headers, exc_info=None):
            captured["status"] = int(status.split()[0])
            captured["headers"] = dict(headers)

        result = b"".join(self.app(env, start_response))
        parsed = json.loads(result.decode("utf-8")) if result else None
        return captured["status"], parsed

    def _token(self, email):
        status, payload = self.request(
            "POST", "/api/v2/auth/login",
            body={"correo": email, "contrasena": self.password},
        )
        self.assertEqual(status, 200, payload)
        return payload["access_token"]

    def test_login_y_perfil_agricola(self):
        username, email, farm_id = self.farmers[0]
        token = self._token(email)
        status, profile = self.request("GET", "/api/v2/auth/me", token)
        self.assertEqual(status, 200, profile)
        self.assertEqual(profile["username"], username)
        self.assertEqual(profile["farms"][0]["farm_id"], farm_id)

    def test_lista_solo_fincas_del_usuario(self):
        username, email, own_farm = self.farmers[0]
        token = self._token(email)
        status, result = self.request("GET", "/api/v2/farms", token)
        self.assertEqual(status, 200, result)
        self.assertEqual([item["farm_id"] for item in result["items"]], [own_farm])

    def test_consulta_finca_propia(self):
        _, email, farm_id = self.farmers[0]
        token = self._token(email)
        status, result = self.request("GET", f"/api/v2/farms/{farm_id}", token)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["farm_id"], farm_id)

    def test_consulta_parcelas_propias(self):
        _, email, farm_id = self.farmers[0]
        token = self._token(email)
        status, result = self.request("GET", f"/api/v2/farms/{farm_id}/plots", token)
        self.assertEqual(status, 200, result)
        self.assertEqual(len(result["items"]), 2)
        self.assertTrue(all(item["farm_id"] == farm_id for item in result["items"]))

    def test_no_puede_consultar_finca_de_otro_agricultor(self):
        _, own_email, _ = self.farmers[0]
        _, _, foreign_farm_id = self.farmers[1]
        token = self._token(own_email)
        status, result = self.request(
            "GET", f"/api/v2/farms/{foreign_farm_id}", token
        )
        self.assertEqual(status, 404, result)

    def test_rutas_protegidas_exigen_token(self):
        for path in ("/api/v2/auth/me", "/api/v2/farms"):
            with self.subTest(path=path):
                status, _ = self.request("GET", path)
                self.assertEqual(status, 401)

    def test_login_con_clave_incorrecta(self):
        email = self.farmers[0][1]
        status, _ = self.request(
            "POST", "/api/v2/auth/login",
            body={"correo": email, "contrasena": "clave-incorrecta-123"},
        )
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
