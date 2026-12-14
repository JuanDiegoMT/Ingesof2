"""Pruebas HTTP de integración para actividades y tareas agrícolas v2."""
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


class PruebasActividadesAgricolasV2(unittest.TestCase):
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
                SELECT u.email,f.farm_id,p.plot_id,cc.crop_cycle_id
                FROM iam.users u JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN farm.plots p ON p.farm_id=f.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                WHERE u.username='farmer01'
                ORDER BY cc.crop_cycle_id LIMIT 1
            """)
            cls.farmer_one=cur.fetchone()
            cur.execute("""
                SELECT u.email,f.farm_id,p.plot_id,cc.crop_cycle_id
                FROM iam.users u JOIN farm.farm_members fm ON fm.user_id=u.user_id
                JOIN farm.farms f ON f.farm_id=fm.farm_id
                JOIN farm.plots p ON p.farm_id=f.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                WHERE u.username='farmer02'
                ORDER BY cc.crop_cycle_id LIMIT 1
            """)
            cls.farmer_two=cur.fetchone()
            cur.execute("SELECT event_type_id FROM ops.event_types WHERE event_type_name='fertilizacion' LIMIT 1")
            row=cur.fetchone(); cls.fertilization_type=row[0] if row else None
            cur.execute("SELECT event_type_id FROM ops.event_types ORDER BY event_type_id LIMIT 1")
            row=cur.fetchone(); cls.any_event_type=row[0] if row else None
            cur.execute("SELECT status_id FROM ops.task_statuses WHERE status_name='pendiente' LIMIT 1")
            row=cur.fetchone(); cls.pending_status=row[0] if row else None
            cur.execute("SELECT status_id FROM ops.task_statuses WHERE status_name='completada' LIMIT 1")
            row=cur.fetchone(); cls.done_status=row[0] if row else None
        if not cls.farmer_one or not cls.farmer_two or not cls.any_event_type or not cls.pending_status or not cls.done_status:
            raise unittest.SkipTest("Faltan ciclos, tipos de evento o estados de tarea. Ejecute database/seeds/reference_data.sql.")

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

    def test_catalogos_y_evento_crud(self):
        email,farm_id,plot_id,cycle_id=self.farmer_one
        token=self.token(email)
        status,types=self.request("GET","/api/v2/activity-types",token)
        self.assertEqual(status,200,types)
        self.assertTrue(types["items"])
        status,created=self.request("POST",f"/api/v2/farms/{farm_id}/activities",token,{
            "plot_id":plot_id,"crop_cycle_id":cycle_id,"event_type_id":self.any_event_type,
            "start_datetime":"2026-12-01T08:00:00-05:00",
            "end_datetime":"2026-12-01T09:00:00-05:00","amount":12.5,"notes":"Actividad de prueba"
        })
        self.assertEqual(status,201,created)
        event_id=created["event_id"]
        try:
            status,own=self.request("GET",f"/api/v2/activities/{event_id}",token)
            self.assertEqual(status,200,own)
            self.assertEqual(own["crop_cycle_id"],cycle_id)
            status,rows=self.request("GET",f"/api/v2/farms/{farm_id}/activities",token)
            self.assertEqual(status,200,rows)
            self.assertTrue(any(x["event_id"]==event_id for x in rows["items"]))
            status,updated=self.request("PATCH",f"/api/v2/activities/{event_id}",token,
                {"notes":"Actividad actualizada","amount":14})
            self.assertEqual(status,200,updated)
            self.assertEqual(updated["notes"],"Actividad actualizada")
            status,deleted=self.request("DELETE",f"/api/v2/activities/{event_id}",token)
            self.assertEqual(status,200,deleted)
        finally:
            self.request("DELETE",f"/api/v2/activities/{event_id}",token)

    def test_actividad_rechaza_ciclo_de_otra_parcela(self):
        email,farm_id,plot_id,_=self.farmer_one
        _,_,_,foreign_cycle=self.farmer_two
        token=self.token(email)
        status,result=self.request("POST",f"/api/v2/farms/{farm_id}/activities",token,{
            "plot_id":plot_id,"crop_cycle_id":foreign_cycle,
            "event_type_id":self.any_event_type
        })
        self.assertEqual(status,404,result)

    def test_aislamiento_de_actividades_entre_granjeros(self):
        email,farm_id,plot_id,cycle_id=self.farmer_one
        foreign_email,foreign_farm,_,_=self.farmer_two
        token=self.token(email); foreign_token=self.token(foreign_email)
        status,created=self.request("POST",f"/api/v2/farms/{farm_id}/activities",token,{
            "plot_id":plot_id,"crop_cycle_id":cycle_id,"event_type_id":self.any_event_type,
            "notes":"Privada de farmer01"
        })
        self.assertEqual(status,201,created)
        event_id=created["event_id"]
        try:
            status,result=self.request("GET",f"/api/v2/activities/{event_id}",foreign_token)
            self.assertEqual(status,404,result)
            status,result=self.request("GET",f"/api/v2/farms/{farm_id}/activities",foreign_token)
            self.assertEqual(status,404,result)
        finally:
            self.request("DELETE",f"/api/v2/activities/{event_id}",token)

    def test_tarea_crud_y_asignacion_a_miembro(self):
        email,farm_id,_,cycle_id=self.farmer_one
        token=self.token(email)
        status,statuses=self.request("GET","/api/v2/task-statuses",token)
        self.assertEqual(status,200,statuses)
        self.assertTrue(statuses["items"])
        status,created=self.request("POST",f"/api/v2/farms/{farm_id}/tasks",token,{
            "crop_cycle_id":cycle_id,"event_type_id":self.fertilization_type or self.any_event_type,
            "assigned_user_id":self._user_id("farmer01"),
            "description":"Aplicar fertilizante al lote","status_id":self.pending_status,
            "scheduled_at":"2026-12-03T07:00:00-05:00"
        })
        self.assertEqual(status,201,created)
        task_id=created["task_id"]
        try:
            status,own=self.request("GET",f"/api/v2/tasks/{task_id}",token)
            self.assertEqual(status,200,own)
            status,updated=self.request("PATCH",f"/api/v2/tasks/{task_id}",token,{
                "status_id":self.done_status,"completed_at":"2026-12-03T08:00:00-05:00"
            })
            self.assertEqual(status,200,updated)
            self.assertEqual(updated["status_id"],self.done_status)
            status,rows=self.request("GET",f"/api/v2/farms/{farm_id}/tasks",token)
            self.assertEqual(status,200,rows)
            self.assertTrue(any(x["task_id"]==task_id for x in rows["items"]))
            status,deleted=self.request("DELETE",f"/api/v2/tasks/{task_id}",token)
            self.assertEqual(status,200,deleted)
        finally:
            self.request("DELETE",f"/api/v2/tasks/{task_id}",token)

    def test_tarea_no_puede_asignarse_a_usuario_de_otra_finca(self):
        email,farm_id,_,cycle_id=self.farmer_one
        foreign_user_id=self._user_id("farmer02")
        token=self.token(email)
        status,result=self.request("POST",f"/api/v2/farms/{farm_id}/tasks",token,{
            "crop_cycle_id":cycle_id,"description":"Tarea con asignado ajeno",
            "assigned_user_id":foreign_user_id
        })
        self.assertEqual(status,400,result)

    def _user_id(self,username):
        with db.connect() as conn,conn.cursor() as cur:
            cur.execute("SELECT user_id FROM iam.users WHERE username=%s",(username,))
            row=cur.fetchone()
        self.assertIsNotNone(row)
        return row[0]

    def test_timestamp_exige_zona_horaria(self):
        email,farm_id,plot_id,cycle_id=self.farmer_one
        token=self.token(email)
        status,result=self.request("POST",f"/api/v2/farms/{farm_id}/activities",token,{
            "plot_id":plot_id,"crop_cycle_id":cycle_id,"event_type_id":self.any_event_type,
            "start_datetime":"2026-12-03T09:00:00"
        })
        self.assertEqual(status,400,result)

    def test_validacion_de_rango_temporal(self):
        email,farm_id,plot_id,cycle_id=self.farmer_one
        token=self.token(email)
        status,result=self.request("POST",f"/api/v2/farms/{farm_id}/activities",token,{
            "plot_id":plot_id,"crop_cycle_id":cycle_id,"event_type_id":self.any_event_type,
            "start_datetime":"2026-12-03T09:00:00-05:00",
            "end_datetime":"2026-12-03T08:00:00-05:00"
        })
        self.assertEqual(status,400,result)


if __name__=="__main__":
    unittest.main()
