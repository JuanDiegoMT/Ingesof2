"""Servicios de inventario para AgroDecide.

El stock se deriva del libro de movimientos; no existe una cantidad editable.
Los movimientos de salida serializan por bodega para evitar carreras concurrentes.
"""
from decimal import Decimal, InvalidOperation

import psycopg
from psycopg import errors

from .dominio import ErrorAPI


def _fail(status, code, message):
    raise ErrorAPI(status, code, message)


def _positive_id(value, field):
    if type(value) is not int or value <= 0:
        _fail(400, "entrada_invalida", f"{field} debe ser un entero positivo.")
    return value


def _quantity(value, field, minimum, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        _fail(400, "entrada_invalida", f"{field} debe ser numérico.")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        _fail(400, "entrada_invalida", f"{field} debe ser numérico.")
    if not number.is_finite() or number < Decimal(str(minimum)):
        _fail(400, "entrada_invalida", f"{field} no cumple el mínimo permitido.")
    return number


def _required_object(data, required, optional=()):
    if (not isinstance(data, dict) or not set(required).issubset(data)
            or set(data) - set(required) - set(optional)):
        _fail(400, "entrada_invalida", "El cuerpo contiene campos faltantes o no admitidos.")


class InventarioAgricola:
    def __init__(self, database_dsn):
        self.database_dsn = database_dsn

    def productos(self):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT p.product_id,p.product_name,p.description,
                       pc.product_category_id,pc.category_name,
                       u.unit_id,u.unit_name,u.unit_symbol
                FROM inv.products p
                LEFT JOIN inv.product_categories pc ON pc.product_category_id=p.product_category_id
                LEFT JOIN monitor.units u ON u.unit_id=p.unit_id
                ORDER BY p.product_name,p.product_id
            """)
            keys=("product_id","product_name","description","product_category_id",
                  "category_name","unit_id","unit_name","unit_symbol")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def crear_producto(self,data):
        _required_object(data,("product_name",),("description","product_category_id","unit_id"))
        name=data["product_name"]
        if not isinstance(name,str) or not name.strip() or len(name.strip())>180:
            _fail(400,"entrada_invalida","product_name debe tener entre 1 y 180 caracteres.")
        description=data.get("description")
        if description is not None and (not isinstance(description,str) or len(description)>2000):
            _fail(400,"entrada_invalida","description no puede superar 2000 caracteres.")
        category_id=data.get("product_category_id")
        unit_id=data.get("unit_id")
        if category_id is not None: category_id=_positive_id(category_id,"product_category_id")
        if unit_id is not None: unit_id=_positive_id(unit_id,"unit_id")
        with psycopg.connect(self.database_dsn) as conn,conn.cursor() as cur:
            if category_id is not None:
                cur.execute("SELECT 1 FROM inv.product_categories WHERE product_category_id=%s",(category_id,))
                if cur.fetchone() is None: _fail(400,"categoria_invalida","La categoría indicada no existe.")
            if unit_id is not None:
                cur.execute("SELECT 1 FROM monitor.units WHERE unit_id=%s",(unit_id,))
                if cur.fetchone() is None: _fail(400,"unidad_invalida","La unidad indicada no existe.")
            cur.execute("""
                INSERT INTO inv.products(product_category_id,unit_id,product_name,description)
                VALUES(%s,%s,%s,%s) RETURNING product_id
            """,(category_id,unit_id,name.strip(),description))
            product_id=cur.fetchone()[0]
        return {"product_id":product_id,"product_name":name.strip(),
                "description":description,"product_category_id":category_id,"unit_id":unit_id}

    def categorias(self):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT product_category_id,category_name FROM inv.product_categories ORDER BY category_name")
            return [{"product_category_id":r[0],"category_name":r[1]} for r in cur.fetchall()]

    def tipos_movimiento(self):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT movement_type_id,movement_type_name,movement_direction
                FROM inv.inventory_movement_types ORDER BY movement_direction,movement_type_name
            """)
            return [{"movement_type_id":r[0],"movement_type_name":r[1],"movement_direction":r[2]}
                    for r in cur.fetchall()]

    def bodegas(self, user_id, farm_id):
        farm_id=_positive_id(farm_id,"farm_id")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s
            """,(user_id,farm_id))
            if cur.fetchone() is None:
                _fail(404,"finca_no_encontrada","La finca no existe o no es accesible.")
            cur.execute("""
                SELECT warehouse_id,farm_id,warehouse_name
                FROM inv.warehouses WHERE farm_id=%s ORDER BY warehouse_id
            """,(farm_id,))
            return [{"warehouse_id":r[0],"farm_id":r[1],"warehouse_name":r[2]}
                    for r in cur.fetchall()]

    def crear_bodega(self,user_id,farm_id,data):
        farm_id=_positive_id(farm_id,"farm_id")
        _required_object(data,("warehouse_name",))
        name=data["warehouse_name"]
        if not isinstance(name,str) or not name.strip() or len(name.strip())>150:
            _fail(400,"entrada_invalida","warehouse_name debe tener entre 1 y 150 caracteres.")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s",(user_id,farm_id))
            if cur.fetchone() is None:
                _fail(404,"finca_no_encontrada","La finca no existe o no es accesible.")
            cur.execute("""
                INSERT INTO inv.warehouses(farm_id,warehouse_name)
                VALUES(%s,%s) RETURNING warehouse_id,farm_id,warehouse_name
            """,(farm_id,name.strip()))
            row=cur.fetchone()
        return {"warehouse_id":row[0],"farm_id":row[1],"warehouse_name":row[2]}

    def stock(self,user_id,farm_id,warehouse_id=None):
        farm_id=_positive_id(farm_id,"farm_id")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM farm.farm_members WHERE user_id=%s AND farm_id=%s
            """,(user_id,farm_id))
            if cur.fetchone() is None:
                _fail(404,"finca_no_encontrada","La finca no existe o no es accesible.")
            params=[farm_id]
            filter_sql=""
            if warehouse_id is not None:
                warehouse_id=_positive_id(warehouse_id,"warehouse_id")
                filter_sql=" AND w.warehouse_id=%s"
                params.append(warehouse_id)
            cur.execute(f"""
                SELECT w.warehouse_id,w.warehouse_name,p.product_id,p.product_name,
                       u.unit_symbol,
                       COALESCE(SUM(CASE WHEN mt.movement_direction='in' THEN m.quantity
                                         WHEN mt.movement_direction='out' THEN -m.quantity END),0) AS stock
                FROM inv.warehouses w
                LEFT JOIN inv.inventory_movements m ON m.warehouse_id=w.warehouse_id
                LEFT JOIN inv.inventory_movement_types mt ON mt.movement_type_id=m.movement_type_id
                LEFT JOIN inv.products p ON p.product_id=m.product_id
                LEFT JOIN monitor.units u ON u.unit_id=p.unit_id
                WHERE w.farm_id=%s {filter_sql}
                GROUP BY w.warehouse_id,w.warehouse_name,p.product_id,p.product_name,u.unit_symbol
                HAVING p.product_id IS NOT NULL
                ORDER BY w.warehouse_id,p.product_name
            """,params)
            keys=("warehouse_id","warehouse_name","product_id","product_name","unit_symbol","available_quantity")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def movimientos(self,user_id,farm_id,warehouse_id):
        farm_id=_positive_id(farm_id,"farm_id")
        warehouse_id=_positive_id(warehouse_id,"warehouse_id")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT 1 FROM farm.farm_members fm
                JOIN inv.warehouses w ON w.farm_id=fm.farm_id
                WHERE fm.user_id=%s AND fm.farm_id=%s AND w.warehouse_id=%s
            """,(user_id,farm_id,warehouse_id))
            if cur.fetchone() is None:
                _fail(404,"bodega_no_encontrada","La bodega no existe o no es accesible.")
            cur.execute("""
                SELECT m.movement_id,m.warehouse_id,m.product_id,p.product_name,
                       m.movement_type_id,mt.movement_type_name,mt.movement_direction,
                       m.quantity,m.unit_cost,m.occurred_at,m.field_event_id,m.created_by
                FROM inv.inventory_movements m
                JOIN inv.products p ON p.product_id=m.product_id
                JOIN inv.inventory_movement_types mt ON mt.movement_type_id=m.movement_type_id
                WHERE m.warehouse_id=%s ORDER BY m.occurred_at DESC,m.movement_id DESC
            """,(warehouse_id,))
            keys=("movement_id","warehouse_id","product_id","product_name","movement_type_id",
                  "movement_type_name","movement_direction","quantity","unit_cost","occurred_at",
                  "field_event_id","created_by")
            return [dict(zip(keys,row)) for row in cur.fetchall()]

    def crear_movimiento(self,user_id,farm_id,warehouse_id,data):
        farm_id=_positive_id(farm_id,"farm_id")
        warehouse_id=_positive_id(warehouse_id,"warehouse_id")
        _required_object(data,("product_id","movement_type_id","quantity"),
                         ("unit_cost","occurred_at","field_event_id"))
        product_id=_positive_id(data["product_id"],"product_id")
        movement_type_id=_positive_id(data["movement_type_id"],"movement_type_id")
        quantity=_quantity(data["quantity"],"quantity","0.0001")
        unit_cost=data.get("unit_cost")
        if unit_cost is not None:
            unit_cost=_quantity(unit_cost,"unit_cost",0,True)
        event_id=data.get("field_event_id")
        if event_id is not None:
            event_id=_positive_id(event_id,"field_event_id")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            # Serializa movimientos por bodega. Evita dos salidas concurrentes
            # que ambas lean el mismo stock previo y lo dejen negativo.
            cur.execute("""
                SELECT w.warehouse_id FROM farm.farm_members fm
                JOIN inv.warehouses w ON w.farm_id=fm.farm_id
                WHERE fm.user_id=%s AND fm.farm_id=%s AND w.warehouse_id=%s
                FOR UPDATE OF w
            """,(user_id,farm_id,warehouse_id))
            if cur.fetchone() is None:
                _fail(404,"bodega_no_encontrada","La bodega no existe o no es accesible.")
            cur.execute("SELECT 1 FROM inv.products WHERE product_id=%s",(product_id,))
            if cur.fetchone() is None:
                _fail(404,"producto_no_encontrado","El producto indicado no existe.")
            cur.execute("""
                SELECT movement_direction FROM inv.inventory_movement_types
                WHERE movement_type_id=%s
            """,(movement_type_id,))
            movement_type=cur.fetchone()
            if movement_type is None:
                _fail(400,"tipo_movimiento_invalido","El tipo de movimiento indicado no existe.")
            if event_id is not None:
                cur.execute("""
                    SELECT 1 FROM ops.field_events e
                    JOIN farm.plots p ON p.plot_id=e.plot_id
                    WHERE e.event_id=%s AND p.farm_id=%s
                """,(event_id,farm_id))
                if cur.fetchone() is None:
                    _fail(404,"evento_no_encontrado","El evento no pertenece a esta finca.")
            direction=movement_type[0]
            if direction=="out":
                cur.execute("""
                    SELECT COALESCE(SUM(CASE WHEN mt.movement_direction='in' THEN m.quantity
                                             WHEN mt.movement_direction='out' THEN -m.quantity END),0)
                    FROM inv.inventory_movements m
                    JOIN inv.inventory_movement_types mt ON mt.movement_type_id=m.movement_type_id
                    WHERE m.warehouse_id=%s AND m.product_id=%s
                """,(warehouse_id,product_id))
                available=cur.fetchone()[0]
                if available < quantity:
                    _fail(409,"stock_insuficiente",
                          f"Stock insuficiente. Disponible: {available}; solicitado: {quantity}.")
            occurred_at=data.get("occurred_at")
            if occurred_at is not None and (not isinstance(occurred_at,str) or len(occurred_at)>50):
                _fail(400,"entrada_invalida","occurred_at debe ser una fecha ISO-8601.")
            try:
                cur.execute("""
                    INSERT INTO inv.inventory_movements
                        (warehouse_id,product_id,movement_type_id,field_event_id,
                         quantity,unit_cost,occurred_at,created_by)
                    VALUES(%s,%s,%s,%s,%s,%s,COALESCE(%s::timestamptz,now()),%s)
                    RETURNING movement_id
                """,(warehouse_id,product_id,movement_type_id,event_id,quantity,unit_cost,occurred_at,user_id))
                movement_id=cur.fetchone()[0]
            except errors.CheckViolation:
                _fail(409,"stock_insuficiente","El movimiento incumple la regla de stock no negativo.")
        return {"movement_id":movement_id,"warehouse_id":warehouse_id,"product_id":product_id,
                "movement_type_id":movement_type_id,"movement_direction":direction,
                "quantity":quantity,"unit_cost":unit_cost,"created_by":user_id}

    def eliminar_movimiento(self,user_id,farm_id,warehouse_id,movement_id):
        farm_id=_positive_id(farm_id,"farm_id")
        warehouse_id=_positive_id(warehouse_id,"warehouse_id")
        movement_id=_positive_id(movement_id,"movement_id")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT w.warehouse_id FROM farm.farm_members fm
                JOIN inv.warehouses w ON w.farm_id=fm.farm_id
                WHERE fm.user_id=%s AND fm.farm_id=%s AND w.warehouse_id=%s
                FOR UPDATE OF w
            """,(user_id,farm_id,warehouse_id))
            if cur.fetchone() is None:
                _fail(404,"bodega_no_encontrada","La bodega no existe o no es accesible.")
            cur.execute("""
                SELECT m.product_id,mt.movement_direction,m.quantity
                FROM inv.inventory_movements m
                JOIN inv.inventory_movement_types mt ON mt.movement_type_id=m.movement_type_id
                WHERE m.movement_id=%s AND m.warehouse_id=%s FOR UPDATE OF m
            """,(movement_id,warehouse_id))
            row=cur.fetchone()
            if row is None:
                _fail(404,"movimiento_no_encontrado","El movimiento no existe.")
            product_id,direction,quantity=row
            if direction=="in":
                cur.execute("""
                    SELECT COALESCE(SUM(CASE WHEN mt.movement_direction='in' THEN m.quantity
                                             WHEN mt.movement_direction='out' THEN -m.quantity END),0)
                    FROM inv.inventory_movements m
                    JOIN inv.inventory_movement_types mt ON mt.movement_type_id=m.movement_type_id
                    WHERE m.warehouse_id=%s AND m.product_id=%s AND m.movement_id<>%s
                """,(warehouse_id,product_id,movement_id))
                if cur.fetchone()[0] < 0:
                    _fail(409,"movimiento_con_dependencias","Eliminar esta entrada dejaría el stock negativo.")
            cur.execute("DELETE FROM inv.inventory_movements WHERE movement_id=%s",(movement_id,))
        return {"deleted":True,"movement_id":movement_id}
