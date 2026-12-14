"""Pruebas HTTP de integración para el libro de inventario v2."""
import io
import json
import os
import sys
import unittest
from wsgiref.util import setup_testing_defaults

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0,ROOT)

from backend import db  # noqa: E402
from agrodecide.v2 import ControladorAgricolaHTTP  # noqa: E402
from agrodecide.identidad_agricola import IdentidadAgricola, TokensAgricolas  # noqa: E402
from agrodecide.seguridad import crear_hash_argon2  # noqa: E402


class PruebasInventarioAgricolaV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        secret=os.environ.get("AGRODECIDE_JWT_SECRET","")
        if len(secret.encode())<32:
            raise unittest.SkipTest("Defina AGRODECIDE_JWT_SECRET (mínimo 32 bytes).")
        cls.password=os.environ.get("AGRODECIDE_DEV_PASSWORD","AgroDecide-dev-2026")
        cls.database_dsn=db.dsn()
        identity=IdentidadAgricola(cls.database_dsn,crear_hash_argon2(),TokensAgricolas(secret))
        cls.app=ControladorAgricolaHTTP(identity,cls.database_dsn)
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT u.email,f.farm_id,w.warehouse_id,m.product_id
                FROM iam.users u
                JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN inv.warehouses w ON w.farm_id=f.farm_id
                JOIN inv.inventory_movements m ON m.warehouse_id=w.warehouse_id
                WHERE u.username='farmer01'
                ORDER BY w.warehouse_id,m.product_id LIMIT 1
            """)
            cls.farmer_one=cur.fetchone()
            cur.execute("""
                SELECT u.email,f.farm_id,w.warehouse_id
                FROM iam.users u JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN inv.warehouses w ON w.farm_id=f.farm_id
                WHERE u.username='farmer02' ORDER BY w.warehouse_id LIMIT 1
            """)
            cls.farmer_two=cur.fetchone()
            cur.execute("SELECT movement_type_id FROM inv.inventory_movement_types WHERE movement_direction='in' ORDER BY movement_type_id LIMIT 1")
            row=cur.fetchone(); cls.in_type=row[0] if row else None
            cur.execute("SELECT movement_type_id FROM inv.inventory_movement_types WHERE movement_direction='out' ORDER BY movement_type_id LIMIT 1")
            row=cur.fetchone(); cls.out_type=row[0] if row else None
        if not cls.farmer_one or not cls.farmer_two or not cls.in_type or not cls.out_type:
            raise unittest.SkipTest("Seed de inventario incompleto: se requieren bodegas, productos y tipos entrada/salida.")

    def request(self,method,path,token=None,body=None):
        env={};setup_testing_defaults(env)
        raw=b"" if body is None else json.dumps(body).encode()
        env.update({"REQUEST_METHOD":method,"PATH_INFO":path,"QUERY_STRING":"",
                    "CONTENT_LENGTH":str(len(raw)),
                    "CONTENT_TYPE":"application/json" if body is not None else "",
                    "wsgi.input":io.BytesIO(raw)})
        if token: env["HTTP_AUTHORIZATION"]="Bearer "+token
        result={}
        def start_response(status, headers, exc_info=None): result["status"]=int(status.split()[0])
        payload=b"".join(self.app(env,start_response))
        return result["status"],json.loads(payload.decode()) if payload else None

    def token(self,email):
        status,payload=self.request("POST","/api/v2/auth/login",
            body={"correo":email,"contrasena":self.password})
        self.assertEqual(status,200,payload)
        return payload["access_token"]

    def test_catalogos_y_stock_inicial(self):
        email,farm_id,warehouse_id,product_id=self.farmer_one
        token=self.token(email)
        for path in ("/api/v2/inventory/products","/api/v2/inventory/categories",
                     "/api/v2/inventory/movement-types"):
            status,result=self.request("GET",path,token)
            self.assertEqual(status,200,result)
            self.assertTrue(result["items"])
        status,warehouses=self.request("GET",f"/api/v2/farms/{farm_id}/warehouses",token)
        self.assertEqual(status,200,warehouses)
        self.assertTrue(any(w["warehouse_id"]==warehouse_id for w in warehouses["items"]))
        status,stock=self.request("GET",f"/api/v2/farms/{farm_id}/inventory/stock",token)
        self.assertEqual(status,200,stock)
        self.assertTrue(any(row["product_id"]==product_id for row in stock["items"]))

    def test_movimientos_entrada_salida_stock_y_eliminacion(self):
        email,farm_id,warehouse_id,product_id=self.farmer_one
        token=self.token(email)
        path=f"/api/v2/farms/{farm_id}/warehouses/{warehouse_id}/movements"
        status,before=self.request("GET",path,token)
        self.assertEqual(status,200,before)
        status,entry=self.request("POST",path,token,{
            "product_id":product_id,"movement_type_id":self.in_type,
            "quantity":7,"unit_cost":1250
        })
        self.assertEqual(status,201,entry)
        entry_id=entry["movement_id"]
        try:
            status,exit_move=self.request("POST",path,token,{
                "product_id":product_id,"movement_type_id":self.out_type,"quantity":2
            })
            self.assertEqual(status,201,exit_move)
            exit_id=exit_move["movement_id"]
            status,stock=self.request("GET",f"/api/v2/farms/{farm_id}/inventory/stock",token)
            self.assertEqual(status,200,stock)
            row=next(x for x in stock["items"] if x["warehouse_id"]==warehouse_id and x["product_id"]==product_id)
            self.assertGreaterEqual(float(row["available_quantity"]),0)
            status,insufficient=self.request("POST",path,token,{
                "product_id":product_id,"movement_type_id":self.out_type,"quantity":10**9
            })
            self.assertEqual(status,409,insufficient)
            status,deleted=self.request("DELETE",path+"/"+str(exit_id),token)
            self.assertEqual(status,200,deleted)
        finally:
            self.request("DELETE",path+"/"+str(entry_id),token)

    def test_aislamiento_de_bodega_entre_agricultores(self):
        email,farm_id,_,_=self.farmer_one
        foreign_email,foreign_farm,foreign_warehouse=self.farmer_two
        token=self.token(email)
        foreign_token=self.token(foreign_email)
        status,result=self.request(
            "GET",f"/api/v2/farms/{foreign_farm}/warehouses",token
        )
        self.assertEqual(status,404,result)
        status,result=self.request(
            "GET",f"/api/v2/farms/{farm_id}/warehouses/{foreign_warehouse}/movements",
            foreign_token
        )
        self.assertEqual(status,404,result)

    def test_movimiento_no_acepta_campos_desconocidos(self):
        email,farm_id,warehouse_id,product_id=self.farmer_one
        token=self.token(email)
        status,result=self.request(
            "POST",f"/api/v2/farms/{farm_id}/warehouses/{warehouse_id}/movements",token,
            {"product_id":product_id,"movement_type_id":self.in_type,"quantity":1,"farm_id":999}
        )
        self.assertEqual(status,400,result)


if __name__=="__main__":
    unittest.main()
