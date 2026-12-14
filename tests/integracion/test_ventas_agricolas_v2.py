"""Pruebas de ventas agrícolas: CRUD, límites de cosecha y aislamiento."""
import io
import json
import os
import sys
import unittest
from datetime import date
from wsgiref.util import setup_testing_defaults

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0,ROOT)
from backend import db  # noqa: E402
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasVentasAgricolasV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret=os.environ.get("AGRODECIDE_JWT_SECRET","")
        cls.password=os.environ.get("AGRODECIDE_DEV_PASSWORD","")
        if len(secret.encode())<32 or not cls.password:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET y AGRODECIDE_DEV_PASSWORD.")
        cls.dsn=db.dsn()
        cls.app=ControladorAgricolaHTTP(
            IdentidadAgricola(cls.dsn,crear_hash_argon2(),TokensAgricolas(secret)),cls.dsn)
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT u.email,f.farm_id,cc.crop_cycle_id
                FROM iam.users u JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN farm.plots p ON p.farm_id=f.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                WHERE u.username='farmer01' ORDER BY cc.crop_cycle_id LIMIT 1
            """)
            cls.farmer=cur.fetchone()
            cur.execute("""
                SELECT u.email,f.farm_id FROM iam.users u
                JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                WHERE u.username='farmer02'
            """)
            cls.other=cur.fetchone()
            cur.execute("SELECT currency_id FROM fin.currencies WHERE currency_code='COP'")
            row=cur.fetchone();cls.cop_id=row[0] if row else None
        if not cls.farmer or not cls.other or not cls.cop_id:
            raise unittest.SkipTest("Se requieren farmer01, farmer02 y moneda COP.")
        cls.email,cls.farm_id,cls.cycle_id=cls.farmer
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                INSERT INTO crop.harvests(crop_cycle_id,harvest_date,gross_weight_kg,rejected_weight_kg,notes)
                VALUES(%s,%s,10,1,'fixture ventas API') RETURNING harvest_id
            """,(cls.cycle_id,date(2026,12,1)))
            cls.harvest_id=cur.fetchone()[0]

    @classmethod
    def tearDownClass(cls):
        if not getattr(cls,"harvest_id",None):return
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("DELETE FROM fin.sales WHERE sale_id IN (SELECT sale_id FROM fin.sale_items WHERE harvest_id=%s)",(cls.harvest_id,))
            cur.execute("DELETE FROM crop.harvests WHERE harvest_id=%s",(cls.harvest_id,))

    def request(self,method,path,token=None,body=None):
        env={};setup_testing_defaults(env)
        raw=b"" if body is None else json.dumps(body).encode()
        env.update({"REQUEST_METHOD":method,"PATH_INFO":path,"QUERY_STRING":"",
                    "CONTENT_LENGTH":str(len(raw)),"CONTENT_TYPE":"application/json" if body is not None else "",
                    "wsgi.input":io.BytesIO(raw)})
        if token:env["HTTP_AUTHORIZATION"]="Bearer "+token
        result={}
        def start_response(status, headers, exc_info=None):result["status"]=int(status.split()[0])
        payload=b"".join(self.app(env,start_response))
        return result["status"],json.loads(payload.decode()) if payload else None

    def token(self,email):
        status,result=self.request("POST","/api/v2/auth/login",body={"correo":email,"contrasena":self.password})
        self.assertEqual(status,200,result);return result["access_token"]

    def test_venta_crud_y_limite_de_cosecha(self):
        token=self.token(self.email)
        body={"currency_id":self.cop_id,"sale_date":"2026-12-01",
              "items":[{"harvest_id":self.harvest_id,"quantity_kg":7,"unit_price":5000}]}
        status,sale=self.request("POST",f"/api/v2/farms/{self.farm_id}/sales",token,body)
        self.assertEqual(status,201,sale);sale_id=sale["sale_id"]
        try:
            self.assertEqual(float(sale["total"]),35000)
            status,listed=self.request("GET",f"/api/v2/farms/{self.farm_id}/sales",token)
            self.assertEqual(status,200,listed)
            self.assertTrue(any(x["sale_id"]==sale_id for x in listed["items"]))
            status,over=self.request("POST",f"/api/v2/farms/{self.farm_id}/sales",token,{
                "currency_id":self.cop_id,"sale_date":"2026-12-01",
                "items":[{"harvest_id":self.harvest_id,"quantity_kg":3,"unit_price":5000}]})
            self.assertEqual(status,409,over)
            status,updated=self.request("PATCH",f"/api/v2/sales/{sale_id}",token,{"sale_date":"2026-12-02"})
            self.assertEqual(status,200,updated);self.assertEqual(updated["status"],"registered")
            status,invalid=self.request("PATCH",f"/api/v2/sales/{sale_id}",token,{"status":"paid"})
            self.assertEqual(status,400,invalid)
            status,deleted=self.request("DELETE",f"/api/v2/sales/{sale_id}",token)
            self.assertEqual(status,200,deleted)
        finally:
            self.request("DELETE",f"/api/v2/sales/{sale_id}",token)

    def test_venta_no_accesible_desde_otra_finca(self):
        token=self.token(self.email);other_token=self.token(self.other[0])
        status,sale=self.request("POST",f"/api/v2/farms/{self.farm_id}/sales",token,{
            "currency_id":self.cop_id,"sale_date":"2026-12-01",
            "items":[{"harvest_id":self.harvest_id,"quantity_kg":2,"unit_price":1000}]})
        self.assertEqual(status,201,sale);sale_id=sale["sale_id"]
        try:
            status,result=self.request("GET",f"/api/v2/sales/{sale_id}",other_token)
            self.assertEqual(status,404,result)
            status,result=self.request("GET",f"/api/v2/farms/{self.farm_id}/sales",other_token)
            self.assertEqual(status,404,result)
        finally:
            self.request("DELETE",f"/api/v2/sales/{sale_id}",token)

    def test_rechaza_cliente_de_otra_finca(self):
        token=self.token(self.email)
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute(
                "INSERT INTO fin.customers(farm_id,customer_name,contact_information) "
                "VALUES(%s,%s,%s) RETURNING customer_id",
                (self.other[1],"Cliente temporal prueba ventas","test-fixture"),
            )
            customer_id=cur.fetchone()[0]
        try:
            status,result=self.request("POST",f"/api/v2/farms/{self.farm_id}/sales",token,{
                "customer_id":customer_id,"currency_id":self.cop_id,"sale_date":"2026-12-01",
                "items":[{"harvest_id":self.harvest_id,"quantity_kg":1,"unit_price":1000}]})
            self.assertEqual(status,404,result)
        finally:
            with db.connect() as conn,conn.cursor() as cur:
                cur.execute("DELETE FROM fin.customers WHERE customer_id=%s",(customer_id,))


if __name__=="__main__":unittest.main()
