"""Autorización v2 con PostgreSQL: consultor de solo lectura y agricultor.

Requiere migraciones, reference_data.sql y seed_dev_farmers antes de ejecutar.
Usar exclusivamente una base de pruebas; la prueba positiva crea y limpia una
observación temporal en la finca de demostración.
"""
import io
import json
import os
import unittest
from datetime import datetime, timezone
from wsgiref.util import setup_testing_defaults

from backend import db
from agrodecide.v2 import crear_app


class PruebasRolesAgricolasV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = os.environ.get("AGRODECIDE_DEV_PASSWORD")
        if not cls.password or not os.environ.get("AGRODECIDE_JWT_SECRET"):
            raise unittest.SkipTest("Configure JWT y contraseña del seed de pruebas.")
        cls.app = crear_app()
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT u.username, fm.farm_id FROM iam.users u
                JOIN farm.farm_members fm ON fm.user_id=u.user_id
                WHERE u.username IN ('farmer01','farmer02','consultor01')
                ORDER BY u.username
            """)
            memberships = cur.fetchall()
            farms = dict(memberships)
            if (len(memberships) != 3 or set(farms) != {'farmer01','farmer02','consultor01'}
                    or farms['consultor01'] != farms['farmer01']
                    or farms['farmer01'] == farms['farmer02']):
                raise RuntimeError("Ejecute el seed actualizado: faltan membresías de demostración.")
            cls.farm = farms['farmer01']
            cls.foreign = farms['farmer02']
            cur.execute("""
                SELECT dd.deployment_id FROM monitor.device_deployments dd
                JOIN monitor.devices d ON d.device_id=dd.device_id
                JOIN farm.plots p ON p.plot_id=dd.plot_id
                WHERE p.farm_id=%s AND d.device_code='NODE_farmer01'
                  AND dd.removed_at IS NULL
                ORDER BY dd.deployment_id LIMIT 1
            """, (cls.farm,))
            deployment = cur.fetchone()
            if deployment is None:
                raise RuntimeError("Falta el despliegue de demostración de farmer01.")
            cls.base = f"/api/v2/farms/{cls.farm}/deployments/{deployment[0]}/observations"

    def request(self, method, path, token=None, body=None):
        payload = b"" if body is None else json.dumps(body).encode("utf-8")
        env = {}
        setup_testing_defaults(env)
        env.update(REQUEST_METHOD=method, PATH_INFO=path, CONTENT_LENGTH=str(len(payload)),
                   CONTENT_TYPE="application/json", HTTP_ORIGIN="http://localhost:8080")
        env["wsgi.input"] = io.BytesIO(payload)
        if token:
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        captured = {}

        def start_response(status, headers, exc_info=None):
            captured["status"] = int(status.split()[0])
            captured["headers"] = dict(headers)

        response = b"".join(self.app(env, start_response))
        self.assertEqual(captured["headers"].get("Access-Control-Allow-Origin"),
                         "http://localhost:8080")
        return captured["status"], json.loads(response) if response else None

    def token(self, username):
        status, data = self.request("POST", "/api/v2/auth/login", body={
            "correo": username + "@agrodecide.co", "contrasena": self.password,
        })
        self.assertEqual(status, 200, data)
        return data["access_token"]

    @staticmethod
    def measurement():
        return {"observed_at": datetime.now(timezone.utc).isoformat(),
                "soil_moisture_vwc_pct": 45, "soil_temperature_c": 19,
                "soil_ph_calibrated": 6.5}

    def assert_forbidden(self, method, path, token, body=None):
        status, data = self.request(method, path, token, body)
        self.assertEqual(status, 403, data)
        self.assertEqual(data["error"]["codigo"], "permiso_insuficiente")

    def test_consultor_login_y_finca_asignada(self):
        token = self.token("consultor01")
        status, profile = self.request("GET", "/api/v2/auth/me", token)
        self.assertEqual(status, 200, profile)
        self.assertEqual(profile["roles"], ["consultor"])
        self.assertEqual(profile["farms"][0]["membership_role"], "consultor")
        status, data = self.request("GET", "/api/v2/farms", token)
        self.assertEqual(status, 200, data)
        self.assertEqual([f["farm_id"] for f in data["items"]], [self.farm])

    def test_consultor_lee_catalogo_y_mediciones(self):
        token = self.token("consultor01")
        status, data = self.request("GET", f"/api/v2/farms/{self.farm}/sensors", token)
        self.assertEqual(status, 200, data)
        self.assertTrue(data["items"], "El catálogo de demostración no debe estar vacío.")
        sensor_id = next(s["sensor_id"] for s in data["items"] if s["device_code"] == "NODE_farmer01")
        status, history = self.request("GET", f"/api/v2/farms/{self.farm}/sensors/{sensor_id}/observations", token)
        self.assertEqual(status, 200, history)
        self.assertTrue(history["items"])
        status, data = self.request("GET", self.base, token)
        self.assertEqual(status, 200, data)
        self.assertTrue(data["items"])

    def test_consultor_no_lee_finca_ajena(self):
        status, data = self.request("GET", f"/api/v2/farms/{self.foreign}", self.token("consultor01"))
        self.assertEqual(status, 404, data)

    def test_consultor_no_puede_crear_medicion_403(self):
        token = self.token("consultor01")
        status, before = self.request("GET", self.base, token)
        self.assertEqual(status, 200, before)
        self.assert_forbidden("POST", self.base, token, self.measurement())
        status, after = self.request("GET", self.base, token)
        self.assertEqual(status, 200, after)
        self.assertEqual(after, before)

    def test_consultor_no_puede_modificar_ni_eliminar_medicion_403(self):
        token = self.token("consultor01")
        status, data = self.request("GET", self.base, token)
        self.assertEqual(status, 200, data)
        self.assertTrue(data["items"])
        before = data["items"][0]
        path = self.base + "/" + str(before["observation_id"])
        self.assert_forbidden("PATCH", path, token, self.measurement())
        self.assert_forbidden("DELETE", path, token)
        status, after = self.request("GET", path, token)
        self.assertEqual(status, 200, after)
        self.assertEqual(after, before)

    def test_consultor_no_puede_escribir_en_otros_modulos(self):
        token = self.token("consultor01")
        for path in (f"/api/v2/farms/{self.farm}/tasks",
                     f"/api/v2/farms/{self.farm}/transactions",
                     "/api/v2/inventory/products"):
            with self.subTest(path=path):
                self.assert_forbidden("POST", path, token, {})

    def test_agricultor_puede_crear_medicion_201(self):
        token = self.token("farmer01")
        status, data = self.request("POST", self.base, token, self.measurement())
        self.assertEqual(status, 201, data)
        path = self.base + "/" + str(data["observation_id"])
        try:
            status, row = self.request("GET", path, token)
            self.assertEqual(status, 200, row)
            self.assertEqual(float(row["soil_moisture_vwc_pct"]), 45)
        finally:
            status, data = self.request("DELETE", path, token)
            self.assertEqual(status, 200, data)

    def test_sin_token_no_puede_escribir_401(self):
        status, data = self.request("POST", self.base, body=self.measurement())
        self.assertEqual(status, 401, data)


if __name__ == "__main__":
    unittest.main()
