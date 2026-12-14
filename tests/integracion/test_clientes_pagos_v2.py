"""Pruebas de clientes y pagos de ventas agrícolas."""
import io
import json
import os
import sys
import unittest
import psycopg
from datetime import date
from wsgiref.util import setup_testing_defaults

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0,ROOT)
from backend import db  # noqa: E402
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasClientesYPagosV2(unittest.TestCase):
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
                SELECT u.user_id,u.email,f.farm_id,cc.crop_cycle_id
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
            cur.execute("SELECT currency_id FROM fin.currencies WHERE currency_code='USD'")
            row=cur.fetchone();cls.usd_id=row[0] if row else None
        if not cls.farmer or not cls.other or not cls.cop_id or not cls.usd_id:
            raise unittest.SkipTest("Se requieren farmer01/farmer02 y monedas COP/USD.")
        cls.user_id,cls.email,cls.farm_id,cls.cycle_id=cls.farmer
        cls.harvest_ids=[];cls.sale_ids=[];cls.customer_ids=[]
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                INSERT INTO crop.harvests(crop_cycle_id,harvest_date,gross_weight_kg,rejected_weight_kg,notes)
                VALUES(%s,%s,20,0,'fixture clientes pagos') RETURNING harvest_id
            """,(cls.cycle_id,date(2026,12,2)))
            cls.harvest_id=cur.fetchone()[0]
            cls.harvest_ids.append(cls.harvest_id)

    @classmethod
    def tearDownClass(cls):
        if not getattr(cls,"harvest_ids",None):return
        cleanup_dsn=(
            os.environ.get("AGRODECIDE_TEST_CLEANUP_DSN")
            or os.environ.get("AGRODECIDE_MIGRATION_DB_URL")
        )
        if not cleanup_dsn:
            raise RuntimeError(
                "Defina AGRODECIDE_TEST_CLEANUP_DSN (rol agro_migrator) "
                "para limpiar fixtures sin dar DELETE sobre el libro de pagos a agro."
            )
        cleanup_dsn=cleanup_dsn.replace(
            "postgresql+psycopg://","postgresql://",1
        )
        with psycopg.connect(cleanup_dsn) as conn,conn.cursor() as cur:
            cur.execute("DELETE FROM fin.sale_payments WHERE sale_id = ANY(%s)",(cls.sale_ids or [0],))
            cur.execute("DELETE FROM fin.sales WHERE sale_id = ANY(%s)",(cls.sale_ids or [0],))
            cur.execute("DELETE FROM fin.customers WHERE customer_id = ANY(%s)",(cls.customer_ids or [0],))
            cur.execute("DELETE FROM crop.harvests WHERE harvest_id = ANY(%s)",(cls.harvest_ids,))

    def request(self,method,path,token=None,body=None):
        env={};setup_testing_defaults(env)
        raw=b"" if body is None else json.dumps(body).encode()
        env.update({"REQUEST_METHOD":method,"PATH_INFO":path,"QUERY_STRING":"",
                    "CONTENT_LENGTH":str(len(raw)),
                    "CONTENT_TYPE":"application/json" if body is not None else "",
                    "wsgi.input":io.BytesIO(raw)})
        if token:env["HTTP_AUTHORIZATION"]="Bearer "+token
        result={}
        def start_response(status, headers, exc_info=None):result["status"]=int(status.split()[0])
        payload=b"".join(self.app(env,start_response))
        return result["status"],json.loads(payload.decode()) if payload else None

    def token(self,email):
        status,result=self.request("POST","/api/v2/auth/login",
            body={"correo":email,"contrasena":self.password})
        self.assertEqual(status,200,result)
        return result["access_token"]

    def create_customer(self,token,name="Cliente prueba"):
        status,result=self.request("POST",f"/api/v2/farms/{self.farm_id}/customers",token,
            {"customer_name":name,"contact_information":"contacto de prueba"})
        self.assertEqual(status,201,result)
        self.customer_ids.append(result["customer_id"])
        return result

    def create_sale(self,token,customer_id):
        status,result=self.request("POST",f"/api/v2/farms/{self.farm_id}/sales",token,{
            "customer_id":customer_id,"currency_id":self.cop_id,"sale_date":"2026-12-02",
            "items":[{"harvest_id":self.harvest_id,"quantity_kg":10,"unit_price":1000}]})
        self.assertEqual(status,201,result)
        self.sale_ids.append(result["sale_id"])
        return result

    def test_customer_crud_y_aislamiento(self):
        token=self.token(self.email);other_token=self.token(self.other[0])
        customer=self.create_customer(token)
        status,listed=self.request("GET",f"/api/v2/farms/{self.farm_id}/customers",token)
        self.assertEqual(status,200,listed)
        self.assertTrue(any(x["customer_id"]==customer["customer_id"] for x in listed["items"]))
        status,updated=self.request("PATCH",f"/api/v2/customers/{customer['customer_id']}",token,
            {"customer_name":"Cliente actualizado"})
        self.assertEqual(status,200,updated)
        self.assertEqual(updated["customer_name"],"Cliente actualizado")
        status,hidden=self.request("GET",f"/api/v2/customers/{customer['customer_id']}",other_token)
        self.assertEqual(status,404,hidden)
        status,deleted=self.request("DELETE",f"/api/v2/customers/{customer['customer_id']}",token)
        self.assertEqual(status,200,deleted)
        self.customer_ids.remove(customer["customer_id"])

    def test_pagos_parciales_saldo_estado_y_trazabilidad(self):
        token=self.token(self.email)
        customer=self.create_customer(token)
        sale=self.create_sale(token,customer["customer_id"]);sale_id=sale["sale_id"]
        status,p1=self.request("POST",f"/api/v2/sales/{sale_id}/payments",token,{
            "amount":4000,"payment_date":"2026-12-02","payment_method":"bank_transfer",
            "reference":"TRX-TEST-001"})
        self.assertEqual(status,201,p1)
        self.assertEqual(p1["sale_status"],"partially_paid")
        self.assertEqual(float(p1["balance_due"]),6000)
        status,over=self.request("POST",f"/api/v2/sales/{sale_id}/payments",token,{
            "amount":7000,"payment_date":"2026-12-02","payment_method":"cash"})
        self.assertEqual(status,409,over)
        status,locked=self.request("PATCH",f"/api/v2/sales/{sale_id}",token,{"currency_id":self.usd_id})
        self.assertEqual(status,409,locked)
        status,p2=self.request("POST",f"/api/v2/sales/{sale_id}/payments",token,{
            "amount":6000,"payment_date":"2026-12-03","payment_method":"cash"})
        self.assertEqual(status,201,p2)
        self.assertEqual(p2["sale_status"],"paid")
        self.assertEqual(float(p2["balance_due"]),0)
        status,detail=self.request("GET",f"/api/v2/sales/{sale_id}",token)
        self.assertEqual(status,200,detail)
        self.assertEqual(detail["status"],"paid")
        self.assertEqual(float(detail["paid_total"]),10000)
        self.assertEqual(float(detail["balance_due"]),0)
        status,history=self.request("GET",f"/api/v2/sales/{sale_id}/payments",token)
        self.assertEqual(status,200,history)
        self.assertEqual(len(history["payments"]),2)
        status,blocked=self.request("DELETE",f"/api/v2/sales/{sale_id}",token)
        self.assertEqual(status,409,blocked)
        status,customer_blocked=self.request("DELETE",f"/api/v2/customers/{customer['customer_id']}",token)
        self.assertEqual(status,409,customer_blocked)


if __name__=="__main__":unittest.main()
