"""Servicios de actividades y tareas agrícolas (ops) para AgroDecide v2."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from uuid import uuid4

import psycopg

from .dominio import ErrorAPI


def _error(status, code, message):
    raise ErrorAPI(status, code, message)


def _id(value, field):
    if type(value) is not int or value <= 0:
        _error(400, "entrada_invalida", f"{field} debe ser un entero positivo.")
    return value


def _obj(data, required=(), optional=()):
    if not isinstance(data, dict) or not set(required).issubset(data) or set(data)-set(required)-set(optional):
        _error(400, "entrada_invalida", "El cuerpo contiene campos faltantes o no admitidos.")


def _text(value, field, maximum, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        _error(400, "entrada_invalida", f"{field} debe tener entre 1 y {maximum} caracteres.")
    return value.strip()


def _timestamp(value, field, nullable=True):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or len(value) > 50:
        _error(400, "fecha_invalida", f"{field} debe ser una fecha ISO-8601.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
    except (ValueError, OverflowError):
        _error(400, "fecha_invalida", f"{field} debe ser ISO-8601 con zona horaria.")
    return parsed


def _nonnegative(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        _error(400, "entrada_invalida", f"{field} debe ser numérico.")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        _error(400, "entrada_invalida", f"{field} debe ser numérico.")
    if not number.is_finite() or number < 0:
        _error(400, "entrada_invalida", f"{field} no puede ser negativo.")
    return number


class ActividadesAgricolas:
    def __init__(self, database_dsn):
        self.database_dsn = database_dsn

    def tipos_evento(self):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT et.event_type_id,et.event_type_name,et.unit_id,u.unit_symbol,u.unit_name
                FROM ops.event_types et LEFT JOIN monitor.units u ON u.unit_id=et.unit_id
                ORDER BY et.event_type_name
            """)
            keys=("event_type_id","event_type_name","unit_id","unit_symbol","unit_name")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def estados_tarea(self):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT status_id,status_name FROM ops.task_statuses ORDER BY status_id")
            return [{"status_id":r[0],"status_name":r[1]} for r in cur.fetchall()]

    def _finca(self, cur, user_id, farm_id):
        cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",(user_id,farm_id))
        if cur.fetchone() is None:
            _error(404,"finca_no_encontrada","La finca no existe o no es accesible.")

    def listar_eventos(self,user_id,farm_id):
        _id(farm_id,"farm_id")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            self._finca(cur,user_id,farm_id)
            cur.execute("""
                SELECT e.event_id,e.event_code,e.plot_id,p.plot_name,e.crop_cycle_id,
                       e.event_type_id,et.event_type_name,e.crop_stage_id,cs.stage_name,
                       e.start_datetime,e.end_datetime,e.amount,et.unit_id,u.unit_symbol,
                       e.notes,e.operator_id
                FROM ops.field_events e
                JOIN farm.plots p ON p.plot_id=e.plot_id
                JOIN ops.event_types et ON et.event_type_id=e.event_type_id
                LEFT JOIN crop.crop_stages cs ON cs.crop_stage_id=e.crop_stage_id
                LEFT JOIN monitor.units u ON u.unit_id=et.unit_id
                WHERE p.farm_id=%s
                ORDER BY e.start_datetime DESC NULLS LAST,e.event_id DESC
            """,(farm_id,))
            keys=("event_id","event_code","plot_id","plot_name","crop_cycle_id","event_type_id",
                  "event_type_name","crop_stage_id","crop_stage_name","start_datetime","end_datetime",
                  "amount","unit_id","unit_symbol","notes","operator_id")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def crear_evento(self,user_id,farm_id,data):
        _id(farm_id,"farm_id")
        _obj(data,("plot_id","event_type_id"),("crop_cycle_id","crop_stage_id",
             "start_datetime","end_datetime","amount","notes"))
        plot_id=_id(data["plot_id"],"plot_id")
        event_type_id=_id(data["event_type_id"],"event_type_id")
        cycle_id=data.get("crop_cycle_id")
        if cycle_id is not None: cycle_id=_id(cycle_id,"crop_cycle_id")
        stage_id=data.get("crop_stage_id")
        if stage_id is not None: stage_id=_id(stage_id,"crop_stage_id")
        start=_timestamp(data.get("start_datetime"),"start_datetime")
        end=_timestamp(data.get("end_datetime"),"end_datetime")
        if start and end and end < start:
            _error(400,"rango_fechas_invalido","end_datetime no puede ser anterior a start_datetime.")
        amount=data.get("amount")
        if amount is not None: amount=_nonnegative(amount,"amount")
        notes=data.get("notes")
        if notes is not None: notes=_text(notes,"notes",4000,nullable=True)
        event_code="ACT-"+uuid4().hex[:20].upper()
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            self._finca(cur,user_id,farm_id)
            cur.execute("SELECT 1 FROM farm.plots WHERE plot_id=%s AND farm_id=%s",(plot_id,farm_id))
            if cur.fetchone() is None: _error(404,"parcela_no_encontrada","La parcela no pertenece a esta finca.")
            if cycle_id is not None:
                cur.execute("SELECT 1 FROM crop.crop_cycles WHERE crop_cycle_id=%s AND plot_id=%s",(cycle_id,plot_id))
                if cur.fetchone() is None: _error(404,"ciclo_no_encontrado","El ciclo no pertenece a la parcela indicada.")
            cur.execute("SELECT 1 FROM ops.event_types WHERE event_type_id=%s",(event_type_id,))
            if cur.fetchone() is None: _error(400,"tipo_evento_invalido","El tipo de actividad no existe.")
            if stage_id is not None:
                cur.execute("SELECT 1 FROM crop.crop_stages WHERE crop_stage_id=%s",(stage_id,))
                if cur.fetchone() is None: _error(400,"etapa_invalida","La etapa fenológica no existe.")
            cur.execute("""
                INSERT INTO ops.field_events(event_code,plot_id,crop_cycle_id,event_type_id,
                    crop_stage_id,start_datetime,end_datetime,amount,notes)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING event_id
            """,(event_code,plot_id,cycle_id,event_type_id,stage_id,start,end,amount,notes))
            event_id=cur.fetchone()[0]
        return {"event_id":event_id,"event_code":event_code,"plot_id":plot_id,
                "crop_cycle_id":cycle_id,"event_type_id":event_type_id,
                "crop_stage_id":stage_id,"start_datetime":start,"end_datetime":end,
                "amount":amount,"notes":notes}

    def obtener_evento(self,user_id,event_id):
        _id(event_id,"event_id")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT e.event_id,e.event_code,p.farm_id,e.plot_id,e.crop_cycle_id,
                       e.event_type_id,et.event_type_name,e.crop_stage_id,cs.stage_name,
                       e.start_datetime,e.end_datetime,e.amount,et.unit_id,u.unit_symbol,
                       e.notes,e.operator_id
                FROM ops.field_events e JOIN farm.plots p ON p.plot_id=e.plot_id
                JOIN farm.farm_members fm ON fm.farm_id=p.farm_id AND fm.user_id=%s
                JOIN ops.event_types et ON et.event_type_id=e.event_type_id
                LEFT JOIN crop.crop_stages cs ON cs.crop_stage_id=e.crop_stage_id
                LEFT JOIN monitor.units u ON u.unit_id=et.unit_id
                WHERE e.event_id=%s
            """,(user_id,event_id))
            row=cur.fetchone()
        if row is None: _error(404,"actividad_no_encontrada","La actividad no existe o no es accesible.")
        keys=("event_id","event_code","farm_id","plot_id","crop_cycle_id","event_type_id",
              "event_type_name","crop_stage_id","crop_stage_name","start_datetime","end_datetime",
              "amount","unit_id","unit_symbol","notes","operator_id")
        return dict(zip(keys,row))

    def actualizar_evento(self,user_id,event_id,data):
        _id(event_id,"event_id")
        allowed=("event_type_id","crop_stage_id","start_datetime","end_datetime","amount","notes")
        _obj(data,optional=allowed)
        if not data: _error(400,"entrada_invalida","Debe indicar al menos un campo para actualizar.")
        current=self.obtener_evento(user_id,event_id)
        values={k:current.get(k) for k in allowed}
        for key,value in data.items():
            if key=="event_type_id": values[key]=_id(value,key)
            elif key=="crop_stage_id": values[key]=None if value is None else _id(value,key)
            elif key in ("start_datetime","end_datetime"): values[key]=_timestamp(value,key)
            elif key=="amount": values[key]=None if value is None else _nonnegative(value,key)
            elif key=="notes": values[key]=_text(value,key,4000,nullable=True)
        if values["start_datetime"] and values["end_datetime"] and values["end_datetime"]<values["start_datetime"]:
            _error(400,"rango_fechas_invalido","end_datetime no puede ser anterior a start_datetime.")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM ops.event_types WHERE event_type_id=%s",(values["event_type_id"],))
            if cur.fetchone() is None: _error(400,"tipo_evento_invalido","El tipo de actividad no existe.")
            if values["crop_stage_id"] is not None:
                cur.execute("SELECT 1 FROM crop.crop_stages WHERE crop_stage_id=%s",(values["crop_stage_id"],))
                if cur.fetchone() is None: _error(400,"etapa_invalida","La etapa fenológica no existe.")
            cur.execute("""
                UPDATE ops.field_events SET event_type_id=%s,crop_stage_id=%s,
                    start_datetime=%s,end_datetime=%s,amount=%s,notes=%s
                WHERE event_id=%s
            """,(values["event_type_id"],values["crop_stage_id"],values["start_datetime"],
                 values["end_datetime"],values["amount"],values["notes"],event_id))
        return self.obtener_evento(user_id,event_id)

    def eliminar_evento(self,user_id,event_id):
        current=self.obtener_evento(user_id,event_id)
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM inv.inventory_movements WHERE field_event_id=%s LIMIT 1",(event_id,))
            if cur.fetchone():
                _error(409,"actividad_con_inventario","La actividad tiene movimientos de inventario asociados; no se puede eliminar.")
            cur.execute("DELETE FROM ops.field_events WHERE event_id=%s",(event_id,))
        return {"deleted":True,"event_id":event_id}

    def listar_tareas(self,user_id,farm_id):
        _id(farm_id,"farm_id")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            self._finca(cur,user_id,farm_id)
            cur.execute("""
                SELECT t.task_id,cc.crop_cycle_id,p.plot_id,t.event_type_id,et.event_type_name,
                       t.assigned_user_id,t.description,t.scheduled_at,t.completed_at,
                       t.status_id,ts.status_name
                FROM ops.agricultural_tasks t
                JOIN crop.crop_cycles cc ON cc.crop_cycle_id=t.crop_cycle_id
                JOIN farm.plots p ON p.plot_id=cc.plot_id
                LEFT JOIN ops.event_types et ON et.event_type_id=t.event_type_id
                LEFT JOIN ops.task_statuses ts ON ts.status_id=t.status_id
                WHERE p.farm_id=%s ORDER BY t.scheduled_at NULLS LAST,t.task_id
            """,(farm_id,))
            keys=("task_id","crop_cycle_id","plot_id","event_type_id","event_type_name",
                  "assigned_user_id","description","scheduled_at","completed_at","status_id","status_name")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def crear_tarea(self,user_id,farm_id,data):
        _id(farm_id,"farm_id")
        _obj(data,("crop_cycle_id","description"),("event_type_id","assigned_user_id",
             "scheduled_at","completed_at","status_id"))
        cycle_id=_id(data["crop_cycle_id"],"crop_cycle_id")
        description=_text(data["description"],"description",2000)
        event_type_id=data.get("event_type_id")
        assigned=data.get("assigned_user_id")
        status_id=data.get("status_id")
        if event_type_id is not None: event_type_id=_id(event_type_id,"event_type_id")
        if assigned is not None: assigned=_id(assigned,"assigned_user_id")
        if status_id is not None: status_id=_id(status_id,"status_id")
        scheduled=_timestamp(data.get("scheduled_at"),"scheduled_at")
        completed=_timestamp(data.get("completed_at"),"completed_at")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            self._finca(cur,user_id,farm_id)
            cur.execute("SELECT 1 FROM crop.crop_cycles cc JOIN farm.plots p ON p.plot_id=cc.plot_id WHERE cc.crop_cycle_id=%s AND p.farm_id=%s",(cycle_id,farm_id))
            if cur.fetchone() is None: _error(404,"ciclo_no_encontrado","El ciclo no pertenece a esta finca.")
            if event_type_id is not None:
                cur.execute("SELECT 1 FROM ops.event_types WHERE event_type_id=%s",(event_type_id,))
                if cur.fetchone() is None: _error(400,"tipo_evento_invalido","El tipo de actividad no existe.")
            if assigned is not None:
                cur.execute("SELECT 1 FROM farm.farm_members WHERE farm_id=%s AND user_id=%s",(farm_id,assigned))
                if cur.fetchone() is None: _error(400,"asignado_invalido","El usuario asignado no pertenece a esta finca.")
            if status_id is not None:
                cur.execute("SELECT 1 FROM ops.task_statuses WHERE status_id=%s",(status_id,))
                if cur.fetchone() is None: _error(400,"estado_invalido","El estado de tarea no existe.")
            cur.execute("""
                INSERT INTO ops.agricultural_tasks(crop_cycle_id,event_type_id,assigned_user_id,
                    description,scheduled_at,completed_at,status_id)
                VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING task_id
            """,(cycle_id,event_type_id,assigned,description,scheduled,completed,status_id))
            task_id=cur.fetchone()[0]
        return {"task_id":task_id,"crop_cycle_id":cycle_id,"event_type_id":event_type_id,
                "assigned_user_id":assigned,"description":description,"scheduled_at":scheduled,
                "completed_at":completed,"status_id":status_id}

    def obtener_tarea(self,user_id,task_id):
        _id(task_id,"task_id")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT t.task_id,p.farm_id,t.crop_cycle_id,p.plot_id,t.event_type_id,et.event_type_name,
                       t.assigned_user_id,t.description,t.scheduled_at,t.completed_at,t.status_id,ts.status_name
                FROM ops.agricultural_tasks t JOIN crop.crop_cycles cc ON cc.crop_cycle_id=t.crop_cycle_id
                JOIN farm.plots p ON p.plot_id=cc.plot_id
                JOIN farm.farm_members fm ON fm.farm_id=p.farm_id AND fm.user_id=%s
                LEFT JOIN ops.event_types et ON et.event_type_id=t.event_type_id
                LEFT JOIN ops.task_statuses ts ON ts.status_id=t.status_id
                WHERE t.task_id=%s
            """,(user_id,task_id))
            row=cur.fetchone()
        if row is None: _error(404,"tarea_no_encontrada","La tarea no existe o no es accesible.")
        keys=("task_id","farm_id","crop_cycle_id","plot_id","event_type_id","event_type_name",
              "assigned_user_id","description","scheduled_at","completed_at","status_id","status_name")
        return dict(zip(keys,row))

    def actualizar_tarea(self,user_id,task_id,data):
        _id(task_id,"task_id")
        allowed=("event_type_id","assigned_user_id","description","scheduled_at","completed_at","status_id")
        _obj(data,optional=allowed)
        if not data: _error(400,"entrada_invalida","Debe indicar al menos un campo para actualizar.")
        current=self.obtener_tarea(user_id,task_id)
        values={k:current.get(k) for k in allowed}
        for key,value in data.items():
            if key in ("event_type_id","assigned_user_id","status_id"):
                values[key]=None if value is None else _id(value,key)
            elif key=="description": values[key]=_text(value,key,2000)
            else: values[key]=_timestamp(value,key)
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            if values["event_type_id"] is not None:
                cur.execute("SELECT 1 FROM ops.event_types WHERE event_type_id=%s",(values["event_type_id"],))
                if cur.fetchone() is None: _error(400,"tipo_evento_invalido","El tipo de actividad no existe.")
            if values["assigned_user_id"] is not None:
                cur.execute("SELECT 1 FROM farm.farm_members WHERE farm_id=%s AND user_id=%s",(current["farm_id"],values["assigned_user_id"]))
                if cur.fetchone() is None: _error(400,"asignado_invalido","El usuario asignado no pertenece a esta finca.")
            if values["status_id"] is not None:
                cur.execute("SELECT 1 FROM ops.task_statuses WHERE status_id=%s",(values["status_id"],))
                if cur.fetchone() is None: _error(400,"estado_invalido","El estado de tarea no existe.")
            cur.execute("""
                UPDATE ops.agricultural_tasks SET event_type_id=%s,assigned_user_id=%s,
                    description=%s,scheduled_at=%s,completed_at=%s,status_id=%s
                WHERE task_id=%s
            """,(values["event_type_id"],values["assigned_user_id"],values["description"],
                 values["scheduled_at"],values["completed_at"],values["status_id"],task_id))
        return self.obtener_tarea(user_id,task_id)

    def eliminar_tarea(self,user_id,task_id):
        self.obtener_tarea(user_id,task_id)
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            cur.execute("DELETE FROM ops.agricultural_tasks WHERE task_id=%s",(task_id,))
        return {"deleted":True,"task_id":task_id}
