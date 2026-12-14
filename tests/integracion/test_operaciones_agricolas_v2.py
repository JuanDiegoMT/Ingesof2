"""Pruebas de integración CRUD para cultivos, cosechas y finanzas en API v2.

Las pruebas crean registros temporales mediante la API y los eliminan al terminar.
Requiere el seed farmer01/farmer02 y las variables de entorno de la suite v2.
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
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasOperacionesAgricolasV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret = os.environ.get("AGRODECIDE_JWT_SECRET", "")
        if len(secret.encode("utf-8")) < 32:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET (mínimo 32 bytes).")
        cls.password = os.environ.get("AGRODECIDE_DEV_PASSWORD", "AgroDecide-dev-2026")
        cls.database_dsn = db.dsn()
        identity = IdentidadAgricola(
            cls.database_dsn, crear_hash_argon2(), TokensAgricolas(secret)
        )
        cls.app = ControladorAgricolaHTTP(identity, cls.database_dsn)
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT ON (u.username) u.username,u.email,f.farm_id,p.plot_id,cv.variety_id
                FROM iam.users u
                JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN farm.plots p ON p.farm_id=f.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                JOIN crop.crop_varieties cv ON cv.variety_id=cc.variety_id
                WHERE u.username IN ('farmer01','farmer02')
                ORDER BY u.username,p.plot_id,cc.crop_cycle_id
            """)
            cls.farmers = cur.fetchall()
            cur.execute("SELECT category_id FROM fin.financial_categories WHERE category_type='expense' ORDER BY category_id LIMIT 1")
            category = cur.fetchone()
            cur.execute("SELECT currency_id FROM fin.currencies WHERE currency_code='COP'")
            currency = cur.fetchone()
        if len(cls.farmers) < 2 or not category or not currency:
            raise unittest.SkipTest("Faltan datos del seed, categoría de gasto o moneda COP.")
        cls.farmer_one, cls.farmer_two = cls.farmers
        cls.expense_category_id = category[0]
        cls.cop_id = currency[0]

    def request(self, method, path, token=None, body=None):
        env = {}
        setup_testing_defaults(env)
        raw = b"" if body is None else json.dumps(body).encode("utf-8")
        env.update({
            "REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "",
            "CONTENT_LENGTH": str(len(raw)),
            "CONTENT_TYPE": "application/json" if body is not None else "",
            "wsgi.input": io.BytesIO(raw),
        })
        if token:
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
        result = {}

        def start_response(status, headers, exc_info=None):
            result["status"] = int(status.split()[0])

        payload = b"".join(self.app(env, start_response))
        return result["status"], json.loads(payload.decode("utf-8")) if payload else None

    def token(self, email):
        status, payload = self.request("POST", "/api/v2/auth/login",
            body={"correo": email, "contrasena": self.password})
        self.assertEqual(status, 200, payload)
        return payload["access_token"]

    def test_catalogo_y_variedades(self):
        token = self.token(self.farmer_one[1])
        status, crops = self.request("GET", "/api/v2/crops", token)
        self.assertEqual(status, 200, crops)
        self.assertTrue(any(c["common_name"] in ("Papa", "Yuca", "Aguacate") for c in crops["items"]))
        crop_id = next(c["crop_id"] for c in crops["items"] if c["common_name"] == "Papa")
        status, varieties = self.request("GET", f"/api/v2/crops/{crop_id}/varieties", token)
        self.assertEqual(status, 200, varieties)
        self.assertTrue(varieties["items"])

    def test_ciclo_cosecha_crud_y_aislamiento(self):
        username, email, farm_id, plot_id, variety_id = self.farmer_one
        _, foreign_email, _, _, _ = self.farmer_two
        token = self.token(email)
        foreign_token = self.token(foreign_email)
        status, created = self.request("POST", f"/api/v2/farms/{farm_id}/crop-cycles", token, {
            "plot_id": plot_id, "variety_id": variety_id,
            "planting_date": "2026-01-10", "expected_harvest_date": "2026-06-10",
            "planted_area_hectares": 0.25, "initial_plant_count": 80,
            "expected_yield_kg": 450,
        })
        self.assertEqual(status, 201, created)
        cycle_id = created["crop_cycle_id"]
        try:
            status, own = self.request("GET", f"/api/v2/crop-cycles/{cycle_id}", token)
            self.assertEqual(status, 200, own)
            status, foreign = self.request("GET", f"/api/v2/crop-cycles/{cycle_id}", foreign_token)
            self.assertEqual(status, 404, foreign)
            status, updated = self.request("PATCH", f"/api/v2/crop-cycles/{cycle_id}", token,
                                           {"expected_yield_kg": 500})
            self.assertEqual(status, 200, updated)
            self.assertEqual(float(updated["expected_yield_kg"]), 500.0)
            status, harvest = self.request("POST", f"/api/v2/crop-cycles/{cycle_id}/harvests", token, {
                "harvest_date": "2026-06-12", "gross_weight_kg": 400,
                "rejected_weight_kg": 20, "notes": "Cosecha de prueba",
            })
            self.assertEqual(status, 201, harvest)
            harvest_id = harvest["harvest_id"]
            status, invalid = self.request("PATCH", f"/api/v2/harvests/{harvest_id}", token,
                                           {"gross_weight_kg": 10})
            self.assertEqual(status, 400, invalid)
            status, updated_harvest = self.request("PATCH", f"/api/v2/harvests/{harvest_id}", token,
                                                     {"gross_weight_kg": 420})
            self.assertEqual(status, 200, updated_harvest)
            status, rows = self.request("GET", f"/api/v2/crop-cycles/{cycle_id}/harvests", token)
            self.assertEqual(status, 200, rows)
            self.assertEqual(len(rows["items"]), 1)
            status, deleted = self.request("DELETE", f"/api/v2/harvests/{harvest_id}", token)
            self.assertEqual(status, 200, deleted)
            status, deleted_cycle = self.request("DELETE", f"/api/v2/crop-cycles/{cycle_id}", token)
            self.assertEqual(status, 200, deleted_cycle)
        finally:
            self.request("DELETE", f"/api/v2/crop-cycles/{cycle_id}", token)

    def test_no_puede_crear_ciclo_en_parcela_ajena(self):
        _, own_email, own_farm, _, _ = self.farmer_one
        _, _, _, foreign_plot, variety_id = self.farmer_two
        token = self.token(own_email)
        status, result = self.request("POST", f"/api/v2/farms/{own_farm}/crop-cycles", token, {
            "plot_id": foreign_plot, "variety_id": variety_id, "planting_date": "2026-02-01"
        })
        self.assertEqual(status, 404, result)

    def _cycle_id_for_test(self, farm_id):
        with db.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT cc.crop_cycle_id FROM crop.crop_cycles cc
                JOIN farm.plots p ON p.plot_id=cc.plot_id
                WHERE p.farm_id=%s ORDER BY cc.crop_cycle_id LIMIT 1
            """, (farm_id,))
            row = cur.fetchone()
        self.assertIsNotNone(row, "La finca de prueba debe tener al menos un ciclo.")
        return row[0]

    def test_transaccion_financiera_crud_resumen_y_aislamiento(self):
        _, email, farm_id, _, _ = self.farmer_one
        _, foreign_email, _, _, _ = self.farmer_two
        token = self.token(email)
        foreign_token = self.token(foreign_email)
        status, created = self.request("POST", f"/api/v2/farms/{farm_id}/transactions", token, {
            "category_id": self.expense_category_id, "currency_id": self.cop_id,
            "transaction_date": "2026-11-30", "amount": 25000,
            "description": "Gasto temporal de prueba", "reference_number": "TEST-V2-001",
            "crop_cycle_id": self._cycle_id_for_test(farm_id), "allocated_amount": 5000,
        })
        self.assertEqual(status, 201, created)
        transaction_id = created["transaction_id"]
        try:
            status, foreign = self.request("GET", f"/api/v2/transactions/{transaction_id}", foreign_token)
            self.assertEqual(status, 404, foreign)
            status, own = self.request("GET", f"/api/v2/transactions/{transaction_id}", token)
            self.assertEqual(status, 200, own)
            self.assertEqual(len(own["allocations"]), 1)
            self.assertEqual(float(own["allocations"][0]["allocated_amount"]), 5000.0)
            status, updated = self.request("PATCH", f"/api/v2/transactions/{transaction_id}", token,
                                           {"amount": 30000})
            self.assertEqual(status, 200, updated)
            self.assertEqual(float(updated["amount"]), 30000.0)
            status, rows = self.request("GET", f"/api/v2/farms/{farm_id}/transactions", token)
            self.assertEqual(status, 200, rows)
            self.assertTrue(any(row["transaction_id"] == transaction_id for row in rows["items"]))
            status, summary = self.request("GET", f"/api/v2/farms/{farm_id}/financial-summary", token)
            self.assertEqual(status, 200, summary)
            self.assertTrue(any(row["currency_code"] == "COP" for row in summary["totals_by_currency"]))
            status, deleted = self.request("DELETE", f"/api/v2/transactions/{transaction_id}", token)
            self.assertEqual(status, 200, deleted)
        finally:
            self.request("DELETE", f"/api/v2/transactions/{transaction_id}", token)

    def test_validaciones_de_cosecha_y_transaccion(self):
        _, email, farm_id, plot_id, variety_id = self.farmer_one
        token = self.token(email)
        status, invalid_cycle = self.request("POST", f"/api/v2/farms/{farm_id}/crop-cycles", token, {
            "plot_id": plot_id, "variety_id": variety_id,
            "planting_date": "2026-08-01", "expected_harvest_date": "2026-07-01",
        })
        self.assertEqual(status, 400, invalid_cycle)
        status, invalid_tx = self.request("POST", f"/api/v2/farms/{farm_id}/transactions", token, {
            "category_id": self.expense_category_id, "currency_id": self.cop_id,
            "transaction_date": "2026-11-30", "amount": -1,
        })
        self.assertEqual(status, 400, invalid_tx)


if __name__ == "__main__":
    unittest.main()
