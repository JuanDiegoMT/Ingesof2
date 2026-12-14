"""Pruebas de rentabilidad por ciclo con separación estricta de monedas."""
import io
import json
import os
import sys
import unittest
from datetime import date
from decimal import Decimal
from wsgiref.util import setup_testing_defaults

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0,ROOT)

from backend import db  # noqa: E402
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasRentabilidadAgricolaV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret=os.environ.get("AGRODECIDE_JWT_SECRET","")
        password=os.environ.get("AGRODECIDE_DEV_PASSWORD","")
        if len(secret.encode("utf-8"))<32:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET (mínimo 32 bytes).")
        if not password:
            raise unittest.SkipTest("Defina AGRODECIDE_DEV_PASSWORD.")
        cls.password=password
        cls.dsn=db.dsn()
        identity=IdentidadAgricola(cls.dsn,crear_hash_argon2(),TokensAgricolas(secret))
        cls.app=ControladorAgricolaHTTP(identity,cls.dsn)
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT u.user_id,u.email,f.farm_id,p.plot_id,cc.crop_cycle_id
                FROM iam.users u
                JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN farm.plots p ON p.farm_id=f.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                WHERE u.username='farmer01'
                ORDER BY cc.crop_cycle_id LIMIT 1
            """)
            cls.farmer=cur.fetchone()
            cur.execute("""
                SELECT u.email,f.farm_id
                FROM iam.users u JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                WHERE u.username='farmer02'
            """)
            cls.other_farmer=cur.fetchone()
            cur.execute("SELECT category_id FROM fin.financial_categories WHERE category_type='expense' ORDER BY category_id LIMIT 1")
            row=cur.fetchone(); cls.expense_category=row[0] if row else None
            cur.execute("SELECT currency_id,currency_code FROM fin.currencies WHERE currency_code IN ('COP','USD')")
            cls.currency_ids={code:currency_id for currency_id,code in cur.fetchall()}
        if not cls.farmer or not cls.other_farmer or not cls.expense_category or set(cls.currency_ids)!={"COP","USD"}:
            raise unittest.SkipTest("Se requieren farmer01/farmer02, ciclo agrícola, categoría de gasto y monedas COP/USD.")
        cls.user_id,cls.email,cls.farm_id,cls.plot_id,cls.cycle_id=cls.farmer
        cls.harvest_id=None
        cls.sale_ids=[]
        cls.transaction_ids=[]
        # Capture the existing cycle totals before adding fixtures. The test
        # validates its own contribution without assuming a pristine farm.
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT currency_code, ingreso_ventas, egreso_asignado,
                       produccion_neta_kg
                FROM fin.vw_crop_profitability
                WHERE crop_cycle_id=%s
            """,(cls.cycle_id,))
            cls.baseline = {
                code: {
                    "sales": Decimal(str(sales or 0)),
                    "expenses": Decimal(str(expenses or 0)),
                }
                for code,sales,expenses,production in cur.fetchall()
                if code is not None
            }
            # Production exists independently of financial rows/currencies.
            # A cycle with no prior COP/USD transactions may have no row in
            # vw_crop_profitability, so read its production baseline directly.
            cur.execute("""
                SELECT produccion_neta_kg
                FROM crop.vw_crop_production
                WHERE crop_cycle_id=%s
            """,(cls.cycle_id,))
            production_row=cur.fetchone()
            cls.baseline_production=Decimal(
                str(production_row[0] or 0) if production_row else "0"
            )
            cur.execute("""
                INSERT INTO crop.harvests(crop_cycle_id,harvest_date,gross_weight_kg,rejected_weight_kg,notes)
                VALUES(%s,%s,10,1,'fixture rentabilidad multimoneda')
                RETURNING harvest_id
            """,(cls.cycle_id,date(2026,12,1)))
            cls.harvest_id=cur.fetchone()[0]
            for code,price,expense in (("COP",20,90),("USD",2,9)):
                cur.execute("""
                    INSERT INTO fin.sales(farm_id,currency_id,sale_date,status)
                    VALUES(%s,%s,%s,'registered') RETURNING sale_id
                """,(cls.farm_id,cls.currency_ids[code],date(2026,12,1)))
                sale_id=cur.fetchone()[0]; cls.sale_ids.append(sale_id)
                cur.execute("""
                    INSERT INTO fin.sale_items(sale_id,harvest_id,quantity_kg,unit_price)
                    VALUES(%s,%s,9,%s)
                """,(sale_id,cls.harvest_id,price))
                cur.execute("""
                    INSERT INTO fin.financial_transactions(
                        farm_id,category_id,currency_id,transaction_date,amount,
                        description,created_by
                    ) VALUES(%s,%s,%s,%s,%s,%s,%s)
                    RETURNING transaction_id
                """,(cls.farm_id,cls.expense_category,cls.currency_ids[code],
                     date(2026,12,1),expense,"fixture rentabilidad "+code,cls.user_id))
                tx_id=cur.fetchone()[0]; cls.transaction_ids.append(tx_id)
                cur.execute("""
                    INSERT INTO fin.transaction_allocations(transaction_id,crop_cycle_id,allocated_amount)
                    VALUES(%s,%s,%s)
                """,(tx_id,cls.cycle_id,expense))

    @classmethod
    def tearDownClass(cls):
        if not getattr(cls,"farmer",None):
            return
        with db.connect() as conn,conn.cursor() as cur:
            if cls.sale_ids:
                cur.execute("DELETE FROM fin.sales WHERE sale_id = ANY(%s)",(cls.sale_ids,))
            if cls.transaction_ids:
                cur.execute("DELETE FROM fin.financial_transactions WHERE transaction_id = ANY(%s)",(cls.transaction_ids,))
            if cls.harvest_id:
                cur.execute("DELETE FROM crop.harvests WHERE harvest_id=%s",(cls.harvest_id,))

    def request(self,method,path,token=None,body=None):
        env={};setup_testing_defaults(env)
        raw=b"" if body is None else json.dumps(body).encode("utf-8")
        env.update({"REQUEST_METHOD":method,"PATH_INFO":path,"QUERY_STRING":"",
                    "CONTENT_LENGTH":str(len(raw)),
                    "CONTENT_TYPE":"application/json" if body is not None else "",
                    "wsgi.input":io.BytesIO(raw)})
        if token: env["HTTP_AUTHORIZATION"]="Bearer "+token
        captured={}
        def start_response(status, headers, exc_info=None): captured["status"]=int(status.split()[0])
        payload=b"".join(self.app(env,start_response))
        return captured["status"],json.loads(payload.decode("utf-8")) if payload else None

    def token(self,email):
        status,payload=self.request("POST","/api/v2/auth/login",
            body={"correo":email,"contrasena":self.password})
        self.assertEqual(status,200,payload)
        return payload["access_token"]

    def test_rentabilidad_separa_cop_y_usd(self):
        token=self.token(self.email)
        status,result=self.request("GET",f"/api/v2/farms/{self.farm_id}/crop-profitability",token)
        self.assertEqual(status,200,result)
        rows=[item for item in result["items"] if item["crop_cycle_id"]==self.cycle_id]
        by_currency={item["currency_code"]:item for item in rows}
        self.assertEqual(set(by_currency),{"COP","USD"})
        for code,added_sales,added_expenses in (
            ("COP",Decimal("180"),Decimal("90")),
            ("USD",Decimal("18"),Decimal("9")),
        ):
            baseline=self.baseline.get(code,{
                "sales":Decimal("0"),
                "expenses":Decimal("0"),
            })
            row=by_currency[code]
            expected_sales=baseline["sales"]+added_sales
            expected_expenses=baseline["expenses"]+added_expenses
            expected_profit=expected_sales-expected_expenses
            expected_cost=(
                expected_expenses
                /(self.baseline_production+Decimal("9"))
            ).quantize(Decimal("0.01"))
            self.assertEqual(Decimal(str(row["sales_revenue"])),expected_sales)
            self.assertEqual(Decimal(str(row["allocated_expenses"])),expected_expenses)
            self.assertEqual(Decimal(str(row["profit"])),expected_profit)
            self.assertEqual(Decimal(str(row["cost_per_kg"])),expected_cost)

    def test_rentabilidad_aislada_por_finca(self):
        other_email,_=self.other_farmer
        token=self.token(other_email)
        status,result=self.request("GET",f"/api/v2/farms/{self.farm_id}/crop-profitability",token)
        self.assertEqual(status,404,result)


if __name__=="__main__":
    unittest.main()
