"""Servicios transaccionales de cultivos, cosechas y finanzas para AgroDecide v2.

Todas las operaciones de finca comprueban pertenencia en la misma consulta
que lee o modifica el recurso. No crea tablas ni altera el esquema existente.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

import psycopg
from psycopg import errors

from .dominio import ErrorAPI


def _error(estado, codigo, mensaje):
    raise ErrorAPI(estado, codigo, mensaje)


def _id(value, field):
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        _error(400, "entrada_invalida", f"{field} debe ser un entero positivo.")
    return value


def _text(value, field, max_length, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_length:
        _error(400, "entrada_invalida", f"{field} debe contener entre 1 y {max_length} caracteres.")
    return value.strip()


def _date(value, field, nullable=False):
    if value is None and nullable:
        return None
    if not isinstance(value, str):
        _error(400, "entrada_invalida", f"{field} debe usar formato YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        _error(400, "entrada_invalida", f"{field} debe usar una fecha válida YYYY-MM-DD.")


def _decimal(value, field, minimum, maximum=None, nullable=False):
    if value is None and nullable:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        _error(400, "entrada_invalida", f"{field} debe ser un número.")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        _error(400, "entrada_invalida", f"{field} debe ser un número.")
    if not number.is_finite() or number < Decimal(str(minimum)):
        _error(400, "entrada_invalida", f"{field} debe ser mayor o igual a {minimum}.")
    if maximum is not None and number > Decimal(str(maximum)):
        _error(400, "entrada_invalida", f"{field} no puede superar {maximum}.")
    return number


def _object(data, required, optional=()):
    if not isinstance(data, dict) or not set(required).issubset(data) or set(data) - set(required) - set(optional):
        fields = ", ".join(sorted(required))
        _error(400, "entrada_invalida", f"Campos requeridos: {fields}. No se admiten campos desconocidos.")


def _as_dict(row, keys):
    return dict(zip(keys, row))


class OperacionesAgricolas:
    def __init__(self, database_dsn):
        self._dsn = database_dsn

    def _conn(self):
        return psycopg.connect(self._dsn)

    def cultivos(self):
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT c.crop_id, c.common_name, c.scientific_name, c.description,
                       count(v.variety_id)::int AS variety_count
                FROM crop.crops c
                LEFT JOIN crop.crop_varieties v ON v.crop_id = c.crop_id
                GROUP BY c.crop_id
                ORDER BY c.common_name, c.crop_id
            """)
            return [_as_dict(r, ("crop_id", "common_name", "scientific_name", "description", "variety_count"))
                    for r in cur.fetchall()]

    def variedades(self, crop_id):
        crop_id = _id(crop_id, "crop_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM crop.crops WHERE crop_id=%s", (crop_id,))
            if cur.fetchone() is None:
                _error(404, "cultivo_no_encontrado", "El cultivo solicitado no existe.")
            cur.execute("""
                SELECT variety_id, crop_id, variety_name, description
                FROM crop.crop_varieties WHERE crop_id=%s
                ORDER BY variety_name, variety_id
            """, (crop_id,))
            return [_as_dict(r, ("variety_id", "crop_id", "variety_name", "description"))
                    for r in cur.fetchall()]

    def listar_ciclos(self, user_id, farm_id):
        farm_id = _id(farm_id, "farm_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",
                        (user_id, farm_id))
            if cur.fetchone() is None:
                _error(404, "finca_no_encontrada", "La finca solicitada no existe.")
            cur.execute("""
                SELECT cc.crop_cycle_id, p.plot_id, p.plot_code, c.crop_id,
                       c.common_name, v.variety_id, v.variety_name,
                       cc.planting_date, cc.expected_harvest_date, cc.actual_end_date,
                       cc.planted_area_hectares, cc.initial_plant_count,
                       cc.expected_yield_kg, st.status_name
                FROM farm.farm_members fm
                JOIN farm.plots p ON p.farm_id=fm.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                JOIN crop.crop_varieties v ON v.variety_id=cc.variety_id
                JOIN crop.crops c ON c.crop_id=v.crop_id
                LEFT JOIN crop.crop_cycle_statuses st ON st.status_id=cc.status_id
                WHERE fm.user_id=%s AND fm.farm_id=%s
                ORDER BY cc.crop_cycle_id
            """, (user_id, farm_id))
            keys = ("crop_cycle_id", "plot_id", "plot_code", "crop_id", "crop_name",
                    "variety_id", "variety_name", "planting_date", "expected_harvest_date",
                    "actual_end_date", "planted_area_hectares", "initial_plant_count",
                    "expected_yield_kg", "status")
            return [_as_dict(r, keys) for r in cur.fetchall()]

    def crear_ciclo(self, user_id, farm_id, data):
        farm_id = _id(farm_id, "farm_id")
        _object(data, ("plot_id", "variety_id", "planting_date"),
                ("expected_harvest_date", "planted_area_hectares", "initial_plant_count",
                 "expected_yield_kg", "status_id"))
        plot_id = _id(data["plot_id"], "plot_id")
        variety_id = _id(data["variety_id"], "variety_id")
        planting = _date(data["planting_date"], "planting_date")
        expected = _date(data.get("expected_harvest_date"), "expected_harvest_date", True)
        if expected and expected < planting:
            _error(400, "fechas_inconsistentes", "La cosecha esperada no puede preceder a la siembra.")
        area = _decimal(data.get("planted_area_hectares"), "planted_area_hectares", "0.0001", nullable=True)
        plants = data.get("initial_plant_count")
        if plants is not None and (type(plants) is not int or plants < 0):
            _error(400, "entrada_invalida", "initial_plant_count debe ser un entero no negativo.")
        yield_kg = _decimal(data.get("expected_yield_kg"), "expected_yield_kg", 0, nullable=True)
        status_id = data.get("status_id")
        if status_id is not None:
            status_id = _id(status_id, "status_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM farm.farm_members fm
                JOIN farm.plots p ON p.farm_id=fm.farm_id
                WHERE fm.user_id=%s AND fm.farm_id=%s AND p.plot_id=%s
            """, (user_id, farm_id, plot_id))
            if cur.fetchone() is None:
                _error(404, "parcela_no_encontrada", "La parcela no pertenece a una finca accesible.")
            cur.execute("SELECT 1 FROM crop.crop_varieties WHERE variety_id=%s", (variety_id,))
            if cur.fetchone() is None:
                _error(404, "variedad_no_encontrada", "La variedad solicitada no existe.")
            if status_id is not None:
                cur.execute("SELECT 1 FROM crop.crop_cycle_statuses WHERE status_id=%s", (status_id,))
                if cur.fetchone() is None:
                    _error(400, "estado_invalido", "El estado de ciclo indicado no existe.")
            cur.execute("""
                INSERT INTO crop.crop_cycles
                    (plot_id,variety_id,planting_date,expected_harvest_date,
                     planted_area_hectares,initial_plant_count,expected_yield_kg,status_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING crop_cycle_id
            """, (plot_id, variety_id, planting, expected, area, plants, yield_kg, status_id))
            cycle_id = cur.fetchone()[0]
        return self.obtener_ciclo(user_id, cycle_id)

    def obtener_ciclo(self, user_id, cycle_id):
        cycle_id = _id(cycle_id, "crop_cycle_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT cc.crop_cycle_id, p.farm_id, p.plot_id, p.plot_code,
                       c.crop_id, c.common_name, v.variety_id, v.variety_name,
                       cc.planting_date, cc.expected_harvest_date, cc.actual_end_date,
                       cc.planted_area_hectares, cc.initial_plant_count,
                       cc.expected_yield_kg, st.status_name
                FROM crop.crop_cycles cc
                JOIN farm.plots p ON p.plot_id=cc.plot_id
                JOIN farm.farm_members fm ON fm.farm_id=p.farm_id AND fm.user_id=%s
                JOIN crop.crop_varieties v ON v.variety_id=cc.variety_id
                JOIN crop.crops c ON c.crop_id=v.crop_id
                LEFT JOIN crop.crop_cycle_statuses st ON st.status_id=cc.status_id
                WHERE cc.crop_cycle_id=%s
            """, (user_id, cycle_id))
            row = cur.fetchone()
        if row is None:
            _error(404, "ciclo_no_encontrado", "El ciclo de cultivo no existe o no es accesible.")
        return _as_dict(row, ("crop_cycle_id", "farm_id", "plot_id", "plot_code", "crop_id",
                              "crop_name", "variety_id", "variety_name", "planting_date",
                              "expected_harvest_date", "actual_end_date", "planted_area_hectares",
                              "initial_plant_count", "expected_yield_kg", "status"))

    def actualizar_ciclo(self, user_id, cycle_id, data):
        cycle = self.obtener_ciclo(user_id, cycle_id)
        allowed = {"expected_harvest_date", "actual_end_date", "planted_area_hectares",
                   "initial_plant_count", "expected_yield_kg", "status_id"}
        if not isinstance(data, dict) or not data or set(data) - allowed:
            _error(400, "entrada_invalida", "Indique al menos un campo editable válido.")
        updates, values = [], []
        if "expected_harvest_date" in data:
            value = _date(data["expected_harvest_date"], "expected_harvest_date", True)
            if value and value < cycle["planting_date"]:
                _error(400, "fechas_inconsistentes", "La cosecha esperada no puede preceder a la siembra.")
            updates.append("expected_harvest_date=%s"); values.append(value)
        if "actual_end_date" in data:
            value = _date(data["actual_end_date"], "actual_end_date", True)
            if value and value < cycle["planting_date"]:
                _error(400, "fechas_inconsistentes", "La fecha final no puede preceder a la siembra.")
            updates.append("actual_end_date=%s"); values.append(value)
        if "planted_area_hectares" in data:
            updates.append("planted_area_hectares=%s")
            values.append(_decimal(data["planted_area_hectares"], "planted_area_hectares", "0.0001", nullable=True))
        if "initial_plant_count" in data:
            value = data["initial_plant_count"]
            if value is not None and (type(value) is not int or value < 0):
                _error(400, "entrada_invalida", "initial_plant_count debe ser un entero no negativo.")
            updates.append("initial_plant_count=%s"); values.append(value)
        if "expected_yield_kg" in data:
            updates.append("expected_yield_kg=%s")
            values.append(_decimal(data["expected_yield_kg"], "expected_yield_kg", 0, nullable=True))
        if "status_id" in data:
            value = data["status_id"]
            if value is not None:
                value = _id(value, "status_id")
            updates.append("status_id=%s"); values.append(value)
        with self._conn() as conn, conn.cursor() as cur:
            if "status_id" in data and value is not None:
                cur.execute("SELECT 1 FROM crop.crop_cycle_statuses WHERE status_id=%s", (value,))
                if cur.fetchone() is None:
                    _error(400, "estado_invalido", "El estado de ciclo indicado no existe.")
            values.append(cycle_id)
            cur.execute(f"UPDATE crop.crop_cycles SET {', '.join(updates)} WHERE crop_cycle_id=%s", values)
        return self.obtener_ciclo(user_id, cycle_id)

    def eliminar_ciclo(self, user_id, cycle_id):
        cycle = self.obtener_ciclo(user_id, cycle_id)
        with self._conn() as conn, conn.cursor() as cur:
            try:
                cur.execute("DELETE FROM crop.crop_cycles WHERE crop_cycle_id=%s", (cycle_id,))
            except (errors.RestrictViolation, errors.ForeignKeyViolation):
                _error(409, "ciclo_con_dependencias", "No se puede eliminar el ciclo porque tiene cosechas u otros registros asociados.")
        return {"deleted": True, "crop_cycle_id": cycle["crop_cycle_id"]}

    def listar_cosechas(self, user_id, cycle_id):
        cycle = self.obtener_ciclo(user_id, cycle_id)
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT harvest_id,crop_cycle_id,harvest_date,gross_weight_kg,rejected_weight_kg,notes
                FROM crop.harvests WHERE crop_cycle_id=%s ORDER BY harvest_date,harvest_id
            """, (cycle["crop_cycle_id"],))
            return [_as_dict(r, ("harvest_id","crop_cycle_id","harvest_date","gross_weight_kg","rejected_weight_kg","notes"))
                    for r in cur.fetchall()]

    def crear_cosecha(self, user_id, cycle_id, data):
        self.obtener_ciclo(user_id, cycle_id)
        _object(data, ("harvest_date", "gross_weight_kg"), ("rejected_weight_kg", "notes"))
        harvest_date = _date(data["harvest_date"], "harvest_date")
        gross = _decimal(data["gross_weight_kg"], "gross_weight_kg", 0)
        rejected = _decimal(data.get("rejected_weight_kg", 0), "rejected_weight_kg", 0)
        if rejected > gross:
            _error(400, "rechazo_excede_cosecha", "El peso rechazado no puede superar el peso bruto.")
        notes = _text(data["notes"], "notes", 2000, True) if "notes" in data else None
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                INSERT INTO crop.harvests(crop_cycle_id,harvest_date,gross_weight_kg,rejected_weight_kg,notes)
                VALUES(%s,%s,%s,%s,%s) RETURNING harvest_id
            """, (cycle_id, harvest_date, gross, rejected, notes))
            harvest_id = cur.fetchone()[0]
        return self.obtener_cosecha(user_id, harvest_id)

    def obtener_cosecha(self, user_id, harvest_id):
        harvest_id = _id(harvest_id, "harvest_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT h.harvest_id,h.crop_cycle_id,h.harvest_date,h.gross_weight_kg,
                       h.rejected_weight_kg,h.notes
                FROM crop.harvests h
                JOIN crop.crop_cycles cc ON cc.crop_cycle_id=h.crop_cycle_id
                JOIN farm.plots p ON p.plot_id=cc.plot_id
                JOIN farm.farm_members fm ON fm.farm_id=p.farm_id AND fm.user_id=%s
                WHERE h.harvest_id=%s
            """, (user_id, harvest_id))
            row = cur.fetchone()
        if row is None:
            _error(404, "cosecha_no_encontrada", "La cosecha no existe o no es accesible.")
        return _as_dict(row, ("harvest_id","crop_cycle_id","harvest_date","gross_weight_kg","rejected_weight_kg","notes"))

    def actualizar_cosecha(self, user_id, harvest_id, data):
        current = self.obtener_cosecha(user_id, harvest_id)
        allowed = {"harvest_date", "gross_weight_kg", "rejected_weight_kg", "notes"}
        if not isinstance(data, dict) or not data or set(data) - allowed:
            _error(400, "entrada_invalida", "Indique al menos un campo editable válido.")
        values = {
            "harvest_date": _date(data.get("harvest_date", current["harvest_date"].isoformat()), "harvest_date"),
            "gross_weight_kg": _decimal(data.get("gross_weight_kg", current["gross_weight_kg"]), "gross_weight_kg", 0),
            "rejected_weight_kg": _decimal(data.get("rejected_weight_kg", current["rejected_weight_kg"]), "rejected_weight_kg", 0),
            "notes": _text(data["notes"], "notes", 2000, True) if "notes" in data else current["notes"],
        }
        if values["rejected_weight_kg"] > values["gross_weight_kg"]:
            _error(400, "rechazo_excede_cosecha", "El peso rechazado no puede superar el peso bruto.")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                UPDATE crop.harvests SET harvest_date=%s,gross_weight_kg=%s,
                    rejected_weight_kg=%s,notes=%s WHERE harvest_id=%s
            """, (*values.values(), harvest_id))
        return self.obtener_cosecha(user_id, harvest_id)

    def eliminar_cosecha(self, user_id, harvest_id):
        self.obtener_cosecha(user_id, harvest_id)
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM crop.harvests WHERE harvest_id=%s", (harvest_id,))
        return {"deleted": True, "harvest_id": harvest_id}

    def categorias_financeiras(self):
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT category_id,category_name,category_type FROM fin.financial_categories ORDER BY category_type,category_name,category_id")
            return [_as_dict(r, ("category_id","category_name","category_type")) for r in cur.fetchall()]

    def listar_transacciones(self, user_id, farm_id):
        farm_id = _id(farm_id, "farm_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT t.transaction_id,t.farm_id,t.category_id,fc.category_name,fc.category_type,
                       t.currency_id,cu.currency_code,t.transaction_date,t.amount,
                       t.description,t.reference_number,t.created_at,
                       COALESCE(a.allocations, '[]'::json) AS allocations
                FROM farm.farm_members fm
                JOIN fin.financial_transactions t ON t.farm_id=fm.farm_id
                JOIN fin.financial_categories fc ON fc.category_id=t.category_id
                JOIN fin.currencies cu ON cu.currency_id=t.currency_id
                LEFT JOIN (
                    SELECT ta.transaction_id,
                           json_agg(json_build_object(
                               'crop_cycle_id', ta.crop_cycle_id,
                               'allocated_amount', ta.allocated_amount
                           ) ORDER BY ta.allocation_id) AS allocations
                    FROM fin.transaction_allocations ta
                    GROUP BY ta.transaction_id
                ) a ON a.transaction_id=t.transaction_id
                WHERE fm.user_id=%s AND fm.farm_id=%s
                ORDER BY t.transaction_date DESC,t.transaction_id DESC
            """, (user_id, farm_id))
            keys=("transaction_id","farm_id","category_id","category_name","category_type","currency_id","currency_code","transaction_date","amount","description","reference_number","created_at","allocations")
            return [_as_dict(r,keys) for r in cur.fetchall()]

    def crear_transaccion(self, user_id, farm_id, data):
        farm_id = _id(farm_id, "farm_id")
        _object(data, ("category_id","currency_id","transaction_date","amount"),
                ("description","reference_number","crop_cycle_id","allocated_amount"))
        category_id = _id(data["category_id"], "category_id")
        currency_id = _id(data["currency_id"], "currency_id")
        tx_date = _date(data["transaction_date"], "transaction_date")
        amount = _decimal(data["amount"], "amount", "0.01")
        description = _text(data["description"], "description", 2000, True) if "description" in data else None
        reference = _text(data["reference_number"], "reference_number", 120, True) if "reference_number" in data else None
        cycle_id = data.get("crop_cycle_id")
        allocation = data.get("allocated_amount")
        if (cycle_id is None) != (allocation is None):
            _error(400, "asignacion_incompleta", "crop_cycle_id y allocated_amount deben enviarse juntos.")
        if cycle_id is not None:
            cycle_id = _id(cycle_id, "crop_cycle_id")
            allocation = _decimal(allocation, "allocated_amount", "0.01")
            if allocation > amount:
                _error(400, "asignacion_excesiva", "La asignación no puede superar el monto de la transacción.")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s", (user_id, farm_id))
            if cur.fetchone() is None:
                _error(404, "finca_no_encontrada", "La finca solicitada no existe.")
            cur.execute("SELECT 1 FROM fin.financial_categories WHERE category_id=%s", (category_id,))
            if cur.fetchone() is None:
                _error(400, "categoria_invalida", "La categoría financiera indicada no existe.")
            cur.execute("SELECT 1 FROM fin.currencies WHERE currency_id=%s", (currency_id,))
            if cur.fetchone() is None:
                _error(400, "moneda_invalida", "La moneda indicada no existe.")
            if cycle_id is not None:
                cur.execute("""
                    SELECT 1 FROM crop.crop_cycles cc
                    JOIN farm.plots p ON p.plot_id=cc.plot_id
                    WHERE cc.crop_cycle_id=%s AND p.farm_id=%s
                """, (cycle_id, farm_id))
                if cur.fetchone() is None:
                    _error(404, "ciclo_no_encontrado", "El ciclo no pertenece a la finca.")
            cur.execute("""
                INSERT INTO fin.financial_transactions
                    (farm_id,category_id,currency_id,transaction_date,amount,description,reference_number,created_by)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING transaction_id
            """, (farm_id,category_id,currency_id,tx_date,amount,description,reference,user_id))
            transaction_id = cur.fetchone()[0]
            if cycle_id is not None:
                try:
                    cur.execute("""
                        INSERT INTO fin.transaction_allocations(transaction_id,crop_cycle_id,allocated_amount)
                        VALUES(%s,%s,%s)
                    """, (transaction_id,cycle_id,allocation))
                except errors.CheckViolation:
                    _error(409, "asignaciones_exceden_monto",
                           "La suma de asignaciones superaría el monto de la transacción.")
        return self.obtener_transaccion(user_id, transaction_id)

    def obtener_transaccion(self, user_id, transaction_id):
        transaction_id = _id(transaction_id, "transaction_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT t.transaction_id,t.farm_id,t.category_id,fc.category_name,fc.category_type,
                       t.currency_id,cu.currency_code,t.transaction_date,t.amount,
                       t.description,t.reference_number,t.created_at,
                       COALESCE(a.allocations, '[]'::json) AS allocations
                FROM fin.financial_transactions t
                JOIN farm.farm_members fm ON fm.farm_id=t.farm_id AND fm.user_id=%s
                JOIN fin.financial_categories fc ON fc.category_id=t.category_id
                JOIN fin.currencies cu ON cu.currency_id=t.currency_id
                LEFT JOIN (
                    SELECT ta.transaction_id,
                           json_agg(json_build_object(
                               'crop_cycle_id', ta.crop_cycle_id,
                               'allocated_amount', ta.allocated_amount
                           ) ORDER BY ta.allocation_id) AS allocations
                    FROM fin.transaction_allocations ta
                    GROUP BY ta.transaction_id
                ) a ON a.transaction_id=t.transaction_id
                WHERE t.transaction_id=%s
            """, (user_id,transaction_id))
            row=cur.fetchone()
        if row is None:
            _error(404, "transaccion_no_encontrada", "La transacción no existe o no es accesible.")
        return _as_dict(row,("transaction_id","farm_id","category_id","category_name","category_type","currency_id","currency_code","transaction_date","amount","description","reference_number","created_at","allocations"))

    def actualizar_transaccion(self, user_id, transaction_id, data):
        current=self.obtener_transaccion(user_id,transaction_id)
        allowed={"category_id","currency_id","transaction_date","amount","description","reference_number"}
        if not isinstance(data,dict) or not data or set(data)-allowed:
            _error(400,"entrada_invalida","Indique al menos un campo editable válido.")
        values={
            "category_id": _id(data.get("category_id",current["category_id"]),"category_id"),
            "currency_id": _id(data.get("currency_id",current["currency_id"]),"currency_id"),
            "transaction_date": _date(data.get("transaction_date",current["transaction_date"].isoformat()),"transaction_date"),
            "amount": _decimal(data.get("amount",current["amount"]),"amount","0.01"),
            "description": _text(data["description"],"description",2000,True) if "description" in data else current["description"],
            "reference_number": _text(data["reference_number"],"reference_number",120,True) if "reference_number" in data else current["reference_number"],
        }
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM fin.financial_categories WHERE category_id=%s",(values["category_id"],))
            if cur.fetchone() is None: _error(400,"categoria_invalida","La categoría financiera indicada no existe.")
            cur.execute("SELECT 1 FROM fin.currencies WHERE currency_id=%s",(values["currency_id"],))
            if cur.fetchone() is None: _error(400,"moneda_invalida","La moneda indicada no existe.")
            cur.execute("""
                SELECT COALESCE(SUM(allocated_amount),0) FROM fin.transaction_allocations
                WHERE transaction_id=%s
            """,(transaction_id,))
            allocated=cur.fetchone()[0]
            if allocated>values["amount"]:
                _error(409,"monto_menor_a_asignaciones","El monto no puede ser inferior a las asignaciones existentes.")
            cur.execute("""
                UPDATE fin.financial_transactions SET category_id=%s,currency_id=%s,
                    transaction_date=%s,amount=%s,description=%s,reference_number=%s
                WHERE transaction_id=%s
            """,(*values.values(),transaction_id))
        return self.obtener_transaccion(user_id,transaction_id)

    def eliminar_transaccion(self,user_id,transaction_id):
        self.obtener_transaccion(user_id,transaction_id)
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM fin.financial_transactions WHERE transaction_id=%s",(transaction_id,))
        return {"deleted":True,"transaction_id":transaction_id}

    def resumen_financiero(self,user_id,farm_id):
        farm_id=_id(farm_id,"farm_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s
            """,(user_id,farm_id))
            if cur.fetchone() is None:
                _error(404,"finca_no_encontrada","La finca solicitada no existe.")
            cur.execute("""
                SELECT cu.currency_code,
                       COALESCE(SUM(t.amount) FILTER (WHERE fc.category_type='income'),0),
                       COALESCE(SUM(t.amount) FILTER (WHERE fc.category_type='expense'),0)
                FROM fin.financial_transactions t
                JOIN fin.financial_categories fc ON fc.category_id=t.category_id
                JOIN fin.currencies cu ON cu.currency_id=t.currency_id
                WHERE t.farm_id=%s
                GROUP BY cu.currency_code ORDER BY cu.currency_code
            """,(farm_id,))
            by_currency=[{"currency_code":r[0],"income":r[1],"expenses":r[2],"profit":r[1]-r[2]} for r in cur.fetchall()]
        # Never add amounts expressed in different currencies.
        single_currency = by_currency[0] if len(by_currency) == 1 else None
        return {"farm_id":farm_id,
                "income":single_currency["income"] if single_currency else None,
                "expenses":single_currency["expenses"] if single_currency else None,
                "profit":single_currency["profit"] if single_currency else None,
                "currency_code":single_currency["currency_code"] if single_currency else None,
                "totals_by_currency":by_currency}

    def rentabilidad_cultivos(self, user_id, farm_id):
        """Rentabilidad por ciclo, conservando cada moneda como una fila separada."""
        farm_id = _id(farm_id, "farm_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",
                (user_id, farm_id),
            )
            if cur.fetchone() is None:
                _error(404, "finca_no_encontrada", "La finca solicitada no existe.")
            cur.execute("""
                SELECT cc.crop_cycle_id, p.plot_id, p.plot_code,
                       c.crop_id, c.common_name, v.variety_id, v.variety_name,
                       cc.planting_date, cc.expected_harvest_date,
                       cc.planted_area_hectares, cc.expected_yield_kg,
                       pr.produccion_neta_kg,
                       CASE WHEN cc.expected_yield_kg > 0
                            THEN round(100 * pr.produccion_neta_kg
                                       / cc.expected_yield_kg, 2)
                            ELSE NULL END AS cumplimiento_rendimiento_pct,
                       pr.ingreso_ventas, pr.egreso_asignado, pr.utilidad,
                       pr.costo_por_kg, pr.currency_id, pr.currency_code
                FROM farm.farm_members fm
                JOIN farm.plots p ON p.farm_id=fm.farm_id
                JOIN crop.crop_cycles cc ON cc.plot_id=p.plot_id
                JOIN crop.crop_varieties v ON v.variety_id=cc.variety_id
                JOIN crop.crops c ON c.crop_id=v.crop_id
                LEFT JOIN fin.vw_crop_profitability pr
                       ON pr.crop_cycle_id=cc.crop_cycle_id
                WHERE fm.user_id=%s AND fm.farm_id=%s
                ORDER BY cc.crop_cycle_id, pr.currency_code NULLS FIRST
            """, (user_id, farm_id))
            keys = (
                "crop_cycle_id", "plot_id", "plot_code", "crop_id", "crop_name",
                "variety_id", "variety_name", "planting_date",
                "expected_harvest_date", "planted_area_hectares",
                "expected_yield_kg", "actual_net_yield_kg",
                "yield_target_completion_pct", "sales_revenue",
                "allocated_expenses", "profit", "cost_per_kg",
                "currency_id", "currency_code",
            )
            items = [_as_dict(row, keys) for row in cur.fetchall()]
        return {"farm_id": farm_id, "items": items}

    def listar_ventas(self, user_id, farm_id):
        farm_id = _id(farm_id, "farm_id")
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",
                (user_id, farm_id),
            )
            if cur.fetchone() is None:
                _error(404, "finca_no_encontrada", "La finca solicitada no existe o no es accesible.")
            cur.execute("""
                SELECT s.sale_id,s.farm_id,s.customer_id,c.customer_name,
                       s.currency_id,cu.currency_code,s.sale_date,s.status,
                       COALESCE(SUM(si.quantity_kg*si.unit_price),0) AS total,
                       COALESCE((SELECT SUM(sp.amount) FROM fin.sale_payments sp WHERE sp.sale_id=s.sale_id),0) AS paid_total,
                       COALESCE(json_agg(json_build_object(
                           'sale_item_id',si.sale_item_id,'harvest_id',si.harvest_id,
                           'quantity_kg',si.quantity_kg,'unit_price',si.unit_price
                       ) ORDER BY si.sale_item_id) FILTER (WHERE si.sale_item_id IS NOT NULL),'[]'::json) AS items
                FROM farm.farm_members fm
                JOIN fin.sales s ON s.farm_id=fm.farm_id
                JOIN fin.currencies cu ON cu.currency_id=s.currency_id
                LEFT JOIN fin.customers c ON c.customer_id=s.customer_id
                LEFT JOIN fin.sale_items si ON si.sale_id=s.sale_id
                WHERE fm.user_id=%s AND fm.farm_id=%s
                GROUP BY s.sale_id,c.customer_name,cu.currency_code
                ORDER BY s.sale_date DESC,s.sale_id DESC
            """, (user_id, farm_id))
            keys=("sale_id","farm_id","customer_id","customer_name","currency_id",
                  "currency_code","sale_date","status","total","paid_total","items")
            items=[_as_dict(row,keys) for row in cur.fetchall()]
            for item in items:
                item["balance_due"]=item["total"]-item["paid_total"]
            return items

    def crear_venta(self, user_id, farm_id, data):
        farm_id = _id(farm_id, "farm_id")
        _object(data, ("currency_id","sale_date","items"), ("customer_id",))
        currency_id = _id(data["currency_id"], "currency_id")
        sale_date = _date(data["sale_date"], "sale_date")
        customer_id = data.get("customer_id")
        if customer_id is not None:
            customer_id = _id(customer_id, "customer_id")
        status = "registered"
        items = data["items"]
        if not isinstance(items,list) or not items:
            _error(400,"items_invalidos","La venta debe contener al menos un ítem.")
        normalized=[]
        for item in items:
            _object(item,("harvest_id","quantity_kg","unit_price"))
            normalized.append({
                "harvest_id":_id(item["harvest_id"],"harvest_id"),
                "quantity_kg":_decimal(item["quantity_kg"],"quantity_kg","0.001"),
                "unit_price":_decimal(item["unit_price"],"unit_price",0),
            })
        requested={}
        for item in normalized:
            requested[item["harvest_id"]]=requested.get(item["harvest_id"],Decimal("0"))+item["quantity_kg"]
        with self._conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",(user_id,farm_id))
            if cur.fetchone() is None:
                _error(404,"finca_no_encontrada","La finca solicitada no existe.")
            cur.execute("SELECT 1 FROM fin.currencies WHERE currency_id=%s",(currency_id,))
            if cur.fetchone() is None:
                _error(400,"moneda_invalida","La moneda indicada no existe.")
            if customer_id is not None:
                cur.execute("SELECT 1 FROM fin.customers WHERE customer_id=%s AND farm_id=%s",(customer_id,farm_id))
                if cur.fetchone() is None:
                    _error(404,"cliente_no_encontrado","El cliente no pertenece a esta finca.")
            # Lock harvest rows in stable order to serialize competing sales.
            for harvest_id in sorted(requested):
                cur.execute("""
                    SELECT h.gross_weight_kg-h.rejected_weight_kg
                    FROM crop.harvests h
                    JOIN crop.crop_cycles cc ON cc.crop_cycle_id=h.crop_cycle_id
                    JOIN farm.plots p ON p.plot_id=cc.plot_id
                    WHERE h.harvest_id=%s AND p.farm_id=%s
                    FOR UPDATE OF h
                """,(harvest_id,farm_id))
                row=cur.fetchone()
                if row is None:
                    _error(404,"cosecha_no_encontrada","La cosecha no existe o no pertenece a esta finca.")
                net_available=row[0]
                cur.execute("""
                    SELECT COALESCE(SUM(si.quantity_kg),0)
                    FROM fin.sale_items si JOIN fin.sales s ON s.sale_id=si.sale_id
                    WHERE si.harvest_id=%s AND s.status <> 'cancelled'
                """,(harvest_id,))
                sold=cur.fetchone()[0]
                if requested[harvest_id] > net_available-sold:
                    _error(409,"stock_cosecha_insuficiente",
                           f"Cantidad disponible de la cosecha {harvest_id}: {net_available-sold} kg.")
            cur.execute("""
                INSERT INTO fin.sales(farm_id,customer_id,currency_id,sale_date,status)
                VALUES(%s,%s,%s,%s,%s) RETURNING sale_id
            """,(farm_id,customer_id,currency_id,sale_date,status))
            sale_id=cur.fetchone()[0]
            for item in normalized:
                cur.execute("""
                    INSERT INTO fin.sale_items(sale_id,harvest_id,quantity_kg,unit_price)
                    VALUES(%s,%s,%s,%s)
                """,(sale_id,item["harvest_id"],item["quantity_kg"],item["unit_price"]))
        return self.obtener_venta(user_id,sale_id)

    def obtener_venta(self,user_id,sale_id):
        sale_id=_id(sale_id,"sale_id")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT s.sale_id,s.farm_id,s.customer_id,c.customer_name,
                       s.currency_id,cu.currency_code,s.sale_date,s.status,
                       COALESCE(SUM(si.quantity_kg*si.unit_price),0) AS total,
                       COALESCE((SELECT SUM(sp.amount) FROM fin.sale_payments sp WHERE sp.sale_id=s.sale_id),0) AS paid_total,
                       COALESCE(json_agg(json_build_object(
                           'sale_item_id',si.sale_item_id,'harvest_id',si.harvest_id,
                           'quantity_kg',si.quantity_kg,'unit_price',si.unit_price
                       ) ORDER BY si.sale_item_id) FILTER (WHERE si.sale_item_id IS NOT NULL),'[]'::json) AS items
                FROM fin.sales s
                JOIN farm.farm_members fm ON fm.farm_id=s.farm_id AND fm.user_id=%s
                JOIN fin.currencies cu ON cu.currency_id=s.currency_id
                LEFT JOIN fin.customers c ON c.customer_id=s.customer_id
                LEFT JOIN fin.sale_items si ON si.sale_id=s.sale_id
                WHERE s.sale_id=%s
                GROUP BY s.sale_id,c.customer_name,cu.currency_code
            """,(user_id,sale_id))
            row=cur.fetchone()
        if row is None:
            _error(404,"venta_no_encontrada","La venta no existe o no es accesible.")
        result=_as_dict(row,("sale_id","farm_id","customer_id","customer_name",
            "currency_id","currency_code","sale_date","status","total","paid_total","items"))
        result["balance_due"]=result["total"]-result["paid_total"]
        return result

    def actualizar_venta(self,user_id,sale_id,data):
        current=self.obtener_venta(user_id,sale_id)
        allowed={"customer_id","currency_id","sale_date"}
        if not isinstance(data,dict) or not data or set(data)-allowed:
            _error(400,"entrada_invalida","Indique cliente, moneda o fecha. El estado se calcula con los pagos.")
        customer_id=data.get("customer_id",current["customer_id"])
        if customer_id is not None: customer_id=_id(customer_id,"customer_id")
        currency_id=_id(data.get("currency_id",current["currency_id"]),"currency_id")
        sale_date=_date(data.get("sale_date",current["sale_date"].isoformat()),"sale_date")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM fin.sales WHERE sale_id=%s FOR UPDATE",(sale_id,))
            if cur.fetchone() is None:
                _error(404,"venta_no_encontrada","La venta no existe o no es accesible.")
            cur.execute("SELECT 1 FROM fin.sale_payments WHERE sale_id=%s LIMIT 1",(sale_id,))
            if cur.fetchone() and currency_id != current["currency_id"]:
                _error(409,"venta_con_pagos","No se puede cambiar la moneda de una venta que ya tiene pagos.")
            if customer_id is not None:
                cur.execute("SELECT 1 FROM fin.customers WHERE customer_id=%s AND farm_id=%s",(customer_id,current["farm_id"]))
                if cur.fetchone() is None: _error(404,"cliente_no_encontrado","El cliente no pertenece a esta finca.")
            cur.execute("SELECT 1 FROM fin.currencies WHERE currency_id=%s",(currency_id,))
            if cur.fetchone() is None: _error(400,"moneda_invalida","La moneda indicada no existe.")
            cur.execute("""
                UPDATE fin.sales SET customer_id=%s,currency_id=%s,sale_date=%s
                WHERE sale_id=%s
            """,(customer_id,currency_id,sale_date,sale_id))
        return self.obtener_venta(user_id,sale_id)

    def eliminar_venta(self,user_id,sale_id):
        self.obtener_venta(user_id,sale_id)
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM fin.sales WHERE sale_id=%s FOR UPDATE",(sale_id,))
            if cur.fetchone() is None:
                _error(404,"venta_no_encontrada","La venta no existe o no es accesible.")
            cur.execute("SELECT 1 FROM fin.sale_payments WHERE sale_id=%s LIMIT 1",(sale_id,))
            if cur.fetchone():
                _error(409,"venta_con_pagos","No se puede eliminar una venta con pagos registrados.")
            cur.execute("DELETE FROM fin.sales WHERE sale_id=%s",(sale_id,))
        return {"deleted":True,"sale_id":sale_id}

    # Customer management -------------------------------------------------
    def listar_clientes(self,user_id,farm_id):
        farm_id=_id(farm_id,"farm_id")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",(user_id,farm_id))
            if cur.fetchone() is None:_error(404,"finca_no_encontrada","La finca no existe o no es accesible.")
            cur.execute("""
                SELECT c.customer_id,c.farm_id,c.customer_name,c.contact_information,
                       COUNT(s.sale_id)::int AS sales_count
                FROM fin.customers c LEFT JOIN fin.sales s ON s.customer_id=c.customer_id
                WHERE c.farm_id=%s
                GROUP BY c.customer_id ORDER BY c.customer_name,c.customer_id
            """,(farm_id,))
            return [_as_dict(r,("customer_id","farm_id","customer_name","contact_information","sales_count")) for r in cur.fetchall()]

    def crear_cliente(self,user_id,farm_id,data):
        farm_id=_id(farm_id,"farm_id")
        _object(data,("customer_name",),("contact_information",))
        name=_text(data["customer_name"],"customer_name",160)
        contact=_text(data.get("contact_information"),"contact_information",500,nullable=True)
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",(user_id,farm_id))
            if cur.fetchone() is None:_error(404,"finca_no_encontrada","La finca no existe o no es accesible.")
            cur.execute("""
                INSERT INTO fin.customers(farm_id,customer_name,contact_information)
                VALUES(%s,%s,%s) RETURNING customer_id
            """,(farm_id,name,contact))
            customer_id=cur.fetchone()[0]
        return self.obtener_cliente(user_id,customer_id)

    def obtener_cliente(self,user_id,customer_id):
        customer_id=_id(customer_id,"customer_id")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT c.customer_id,c.farm_id,c.customer_name,c.contact_information,
                       COUNT(s.sale_id)::int AS sales_count
                FROM fin.customers c
                JOIN farm.farm_members fm ON fm.farm_id=c.farm_id AND fm.user_id=%s
                LEFT JOIN fin.sales s ON s.customer_id=c.customer_id
                WHERE c.customer_id=%s
                GROUP BY c.customer_id
            """,(user_id,customer_id))
            row=cur.fetchone()
        if row is None:_error(404,"cliente_no_encontrado","El cliente no existe o no es accesible.")
        return _as_dict(row,("customer_id","farm_id","customer_name","contact_information","sales_count"))

    def actualizar_cliente(self,user_id,customer_id,data):
        current=self.obtener_cliente(user_id,customer_id)
        allowed={"customer_name","contact_information"}
        if not isinstance(data,dict) or not data or set(data)-allowed:
            _error(400,"entrada_invalida","Indique nombre o información de contacto.")
        name=_text(data.get("customer_name",current["customer_name"]),"customer_name",160)
        contact=_text(data.get("contact_information",current["contact_information"]),"contact_information",500,nullable=True)
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                UPDATE fin.customers SET customer_name=%s,contact_information=%s
                WHERE customer_id=%s AND farm_id=%s
            """,(name,contact,customer_id,current["farm_id"]))
        return self.obtener_cliente(user_id,customer_id)

    def eliminar_cliente(self,user_id,customer_id):
        current=self.obtener_cliente(user_id,customer_id)
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("SELECT 1 FROM fin.sales WHERE customer_id=%s LIMIT 1",(customer_id,))
            if cur.fetchone():
                _error(409,"cliente_con_ventas","No se puede eliminar un cliente con ventas históricas.")
            cur.execute("DELETE FROM fin.customers WHERE customer_id=%s AND farm_id=%s",
                        (customer_id,current["farm_id"]))
        return {"deleted":True,"customer_id":customer_id}

    # Sale payments -------------------------------------------------------
    def listar_pagos(self,user_id,sale_id):
        sale_id=_id(sale_id,"sale_id")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT s.sale_id,s.farm_id,s.currency_id,cu.currency_code,
                       COALESCE((SELECT SUM(si.quantity_kg*si.unit_price) FROM fin.sale_items si WHERE si.sale_id=s.sale_id),0) AS sale_total,
                       COALESCE(SUM(p.amount),0) AS paid_total
                FROM fin.sales s
                JOIN farm.farm_members fm ON fm.farm_id=s.farm_id AND fm.user_id=%s
                JOIN fin.currencies cu ON cu.currency_id=s.currency_id
                LEFT JOIN fin.sale_payments p ON p.sale_id=s.sale_id
                WHERE s.sale_id=%s
                GROUP BY s.sale_id,cu.currency_code
            """,(user_id,sale_id))
            sale=cur.fetchone()
            if sale is None:_error(404,"venta_no_encontrada","La venta no existe o no es accesible.")
            cur.execute("""
                SELECT payment_id,sale_id,amount,payment_date,payment_method,
                       reference,notes,received_by,created_at
                FROM fin.sale_payments WHERE sale_id=%s
                ORDER BY payment_date,payment_id
            """,(sale_id,))
            payments=[_as_dict(r,("payment_id","sale_id","amount","payment_date","payment_method","reference","notes","received_by","created_at")) for r in cur.fetchall()]
        total=_as_dict(sale,("sale_id","farm_id","currency_id","currency_code","sale_total","paid_total"))
        total["balance_due"]=total["sale_total"]-total["paid_total"]
        total["payments"]=payments
        return total

    def registrar_pago(self,user_id,sale_id,data):
        sale_id=_id(sale_id,"sale_id")
        _object(data,("amount","payment_date","payment_method"),("reference","notes"))
        amount=_decimal(data["amount"],"amount","0.01")
        payment_date=_date(data["payment_date"],"payment_date")
        method=data["payment_method"]
        if method not in ("cash","bank_transfer","mobile_money","check","other"):
            _error(400,"metodo_pago_invalido","Método permitido: cash, bank_transfer, mobile_money, check u other.")
        reference=_text(data.get("reference"),"reference",120,nullable=True)
        notes=_text(data.get("notes"),"notes",500,nullable=True)
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT s.status,
                       COALESCE((SELECT SUM(si.quantity_kg*si.unit_price) FROM fin.sale_items si WHERE si.sale_id=s.sale_id),0)
                FROM fin.sales s
                JOIN farm.farm_members fm ON fm.farm_id=s.farm_id AND fm.user_id=%s
                WHERE s.sale_id=%s FOR UPDATE OF s
            """,(user_id,sale_id))
            row=cur.fetchone()
            if row is None:_error(404,"venta_no_encontrada","La venta no existe o no es accesible.")
            status,sale_total=row
            if status=="cancelled":_error(409,"venta_cancelada","No se pueden registrar pagos para una venta cancelada.")
            cur.execute("SELECT COALESCE(SUM(amount),0) FROM fin.sale_payments WHERE sale_id=%s",(sale_id,))
            paid=cur.fetchone()[0]
            balance=sale_total-paid
            if amount>balance:
                _error(409,"pago_excede_saldo",f"El saldo pendiente es {balance}.")
            cur.execute("""
                INSERT INTO fin.sale_payments(sale_id,amount,payment_date,payment_method,reference,notes,received_by)
                VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING payment_id
            """,(sale_id,amount,payment_date,method,reference,notes,user_id))
            payment_id=cur.fetchone()[0]
            new_paid=paid+amount
            new_status="paid" if new_paid==sale_total else "partially_paid"
            cur.execute("UPDATE fin.sales SET status=%s WHERE sale_id=%s",(new_status,sale_id))
        result=self.obtener_pago(user_id,payment_id)
        result["sale_status"]=new_status
        result["balance_due"]=sale_total-new_paid
        return result

    def obtener_pago(self,user_id,payment_id):
        payment_id=_id(payment_id,"payment_id")
        with self._conn() as conn,conn.cursor() as cur:
            cur.execute("""
                SELECT p.payment_id,p.sale_id,p.amount,p.payment_date,p.payment_method,
                       p.reference,p.notes,p.received_by,p.created_at,s.farm_id,
                       s.currency_id,cu.currency_code
                FROM fin.sale_payments p
                JOIN fin.sales s ON s.sale_id=p.sale_id
                JOIN farm.farm_members fm ON fm.farm_id=s.farm_id AND fm.user_id=%s
                JOIN fin.currencies cu ON cu.currency_id=s.currency_id
                WHERE p.payment_id=%s
            """,(user_id,payment_id))
            row=cur.fetchone()
        if row is None:_error(404,"pago_no_encontrado","El pago no existe o no es accesible.")
        return _as_dict(row,("payment_id","sale_id","amount","payment_date","payment_method",
            "reference","notes","received_by","created_at","farm_id","currency_id","currency_code"))
