"""Seed de desarrollo: cinco granjeros de demostración para AgroDecide 2.0.

Crea 5 granjeros (farmer01..farmer05) y un consultor de solo lectura
(consultor01), asignado a la finca de farmer01. Cada granjero posee UNA finca,
con parcelas, un ciclo de cultivo, un gasto, inventario y mediciones de sensor
simuladas. Distribuye papa, yuca y aguacate; al menos una finca tiene varios
cultivos.

Es **idempotente**: correrlo dos veces no duplica datos (si el granjero ya
posee una finca, se omite su bloque). Las contraseñas se guardan como hashes
**Argon2id** (con sal independiente por usuario). La contraseña de desarrollo
se toma de AGRODECIDE_DEV_PASSWORD (no se commitea una contraseña de producción).

Uso:
    python -m database.seeds.seed_dev_farmers
"""

import os
import sys

from argon2 import PasswordHasher

# Permite correrlo como script o como módulo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from backend import db  # noqa: E402

PH = PasswordHasher()
DEV_PASSWORD = os.environ.get("AGRODECIDE_DEV_PASSWORD", "AgroDecide-dev-2026")

# username, correo, nombre, cultivos (el primero es el principal)
FARMERS = [
    ("farmer01", "farmer01@agrodecide.co", "Granjero Uno",    ["Papa", "Yuca"]),   # varios cultivos
    ("farmer02", "farmer02@agrodecide.co", "Granjero Dos",    ["Yuca"]),
    ("farmer03", "farmer03@agrodecide.co", "Granjero Tres",   ["Aguacate"]),
    ("farmer04", "farmer04@agrodecide.co", "Granjero Cuatro", ["Papa"]),
    ("farmer05", "farmer05@agrodecide.co", "Granjero Cinco",  ["Aguacate"]),
]


def _id_por(cur, consulta, args, insertar=None):
    """Devuelve el id de una fila existente o la crea (idempotente)."""
    cur.execute(consulta, args)
    fila = cur.fetchone()
    if fila:
        return fila[0]
    if insertar is None:
        return None
    cur.execute(insertar[0], insertar[1])
    return cur.fetchone()[0]


def _rol_agricultor(cur):
    return _id_por(
        cur,
        "SELECT role_id FROM iam.roles WHERE role_name='agricultor'", (),
        ("INSERT INTO iam.roles(role_name,description) VALUES('agricultor','Dueño de su finca') RETURNING role_id", ()),
    )


def _crop_id(cur, nombre):
    return _id_por(
        cur,
        "SELECT crop_id FROM crop.crops WHERE common_name=%s", (nombre,),
        ("INSERT INTO crop.crops(common_name) VALUES(%s) RETURNING crop_id", (nombre,)),
    )


def _lookup_basicos(cur):
    """Moneda, categoría de gasto, tipo de movimiento de entrada (crea si faltan)."""
    cop = _id_por(cur, "SELECT currency_id FROM fin.currencies WHERE currency_code='COP'", (),
                  ("INSERT INTO fin.currencies(currency_code,currency_name) VALUES('COP','Peso colombiano') RETURNING currency_id", ()))
    gasto = _id_por(cur, "SELECT category_id FROM fin.financial_categories WHERE category_name='Fertilizantes'", (),
                    ("INSERT INTO fin.financial_categories(category_name,category_type) VALUES('Fertilizantes','expense') RETURNING category_id", ()))
    entrada = _id_por(cur, "SELECT movement_type_id FROM inv.inventory_movement_types WHERE movement_type_name='entrada'", (),
                      ("INSERT INTO inv.inventory_movement_types(movement_type_name,movement_direction) VALUES('entrada','in') RETURNING movement_type_id", ()))
    salida = _id_por(cur, "SELECT movement_type_id FROM inv.inventory_movement_types WHERE movement_type_name='salida'", (),
                     ("INSERT INTO inv.inventory_movement_types(movement_type_name,movement_direction) VALUES('salida','out') RETURNING movement_type_id", ()))

    # Catálogo global de inventario: se completa aunque los cinco granjeros
    # ya existan, porque _lookup_basicos se ejecuta en cada corrida del seed.
    for category_name in ("Fertilizantes", "Semillas", "Plaguicidas",
                          "Herramientas", "Combustibles", "Otros"):
        cur.execute("""
            INSERT INTO inv.product_categories(category_name)
            VALUES(%s) ON CONFLICT (category_name) DO NOTHING
        """, (category_name,))
    return cop, gasto, entrada, salida


def _crear_granjero(cur, username, correo, nombre, cultivos, rol_id, basicos):
    cop, cat_gasto, mov_entrada, _mov_salida = basicos

    # Usuario (idempotente por username) con hash Argon2id
    user_id = _id_por(
        cur,
        "SELECT user_id FROM iam.users WHERE username=%s", (username,),
        ("INSERT INTO iam.users(username,email,full_name,password_hash) "
         "VALUES(%s,%s,%s,%s) RETURNING user_id",
         (username, correo, nombre, PH.hash(DEV_PASSWORD))),
    )
    cur.execute(
        "INSERT INTO iam.user_roles(user_id,role_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",
        (user_id, rol_id),
    )

    # ¿Ya posee una finca? -> idempotencia: no recrear su bloque
    cur.execute("SELECT 1 FROM farm.farm_members WHERE user_id=%s LIMIT 1", (user_id,))
    if cur.fetchone():
        return user_id, False

    # Finca + membresía como dueño
    cur.execute(
        "INSERT INTO farm.farms(farm_name,description) VALUES(%s,%s) RETURNING farm_id",
        (f"Finca {nombre}", f"Finca de demostración de {username}"),
    )
    farm_id = cur.fetchone()[0]
    cur.execute(
        "INSERT INTO farm.farm_members(farm_id,user_id,role_id) VALUES(%s,%s,%s)",
        (farm_id, user_id, rol_id),
    )

    # Dos parcelas
    plots = []
    for i in (1, 2):
        cur.execute(
            "INSERT INTO farm.plots(farm_id,plot_code,plot_name,area_hectares) "
            "VALUES(%s,%s,%s,%s) RETURNING plot_id",
            (farm_id, f"{username}-P{i}", f"Lote {i}", 1.5 * i),
        )
        plots.append(cur.fetchone()[0])

    # Un ciclo de cultivo por cada cultivo asignado (en la primera parcela)
    for nombre_cultivo in cultivos:
        crop_id = _crop_id(cur, nombre_cultivo)
        cur.execute(
            "INSERT INTO crop.crop_varieties(crop_id,variety_name) VALUES(%s,'común') "
            "ON CONFLICT (crop_id,variety_name) DO NOTHING",
            (crop_id,),
        )
        cur.execute(
            "SELECT variety_id FROM crop.crop_varieties WHERE crop_id=%s AND variety_name='común'",
            (crop_id,),
        )
        variety_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO crop.crop_cycles(plot_id,variety_id,planting_date,planted_area_hectares,"
            "initial_plant_count,expected_yield_kg) VALUES(%s,%s,CURRENT_DATE,%s,%s,%s)",
            (plots[0], variety_id, 1.0, 100, 1200.0),
        )

    # Un gasto (transacción financiera)
    cur.execute(
        "INSERT INTO fin.financial_transactions(farm_id,category_id,currency_id,transaction_date,amount,description,created_by) "
        "VALUES(%s,%s,%s,CURRENT_DATE,%s,'Compra de fertilizante',%s)",
        (farm_id, cat_gasto, cop, 150000, user_id),
    )

    # Inventario: producto + movimiento de entrada
    cur.execute("INSERT INTO inv.products(product_name) VALUES(%s) RETURNING product_id",
                (f"Fertilizante {username}",))
    product_id = cur.fetchone()[0]
    cur.execute("INSERT INTO inv.warehouses(farm_id,warehouse_name) VALUES(%s,'Bodega principal') RETURNING warehouse_id",
                (farm_id,))
    warehouse_id = cur.fetchone()[0]
    cur.execute(
        "INSERT INTO inv.inventory_movements(warehouse_id,product_id,movement_type_id,quantity,unit_cost,created_by) "
        "VALUES(%s,%s,%s,%s,%s,%s)",
        (warehouse_id, product_id, mov_entrada, 50, 3000, user_id),
    )

    # Sensor simulado: dispositivo + despliegue + dos observaciones
    cur.execute("INSERT INTO monitor.devices(device_code,device_name) VALUES(%s,%s) RETURNING device_id",
                (f"NODE_{username}", f"Nodo {username}"))
    device_id = cur.fetchone()[0]
    cur.execute(
        "INSERT INTO monitor.device_deployments(device_id,plot_id,sensor_depth_cm,sampling_interval_minutes,telemetry_availability_target) "
        "VALUES(%s,%s,20,60,95) RETURNING deployment_id",
        (device_id, plots[0]),
    )
    deployment_id = cur.fetchone()[0]
    for h, hum in ((1, 38.5), (2, 41.0)):
        cur.execute(
            "INSERT INTO iot.iot_observations(deployment_id,observed_at,soil_moisture_vwc_pct,soil_temperature_c) "
            "VALUES(%s, now() - (%s || ' hour')::interval, %s, 27.0)",
            (deployment_id, h, hum),
        )

    return user_id, True


def _crear_consultor(cur):
    """Cuenta de demostración con acceso de lectura a la finca de farmer01."""
    rol_id = _id_por(
        cur,
        "SELECT role_id FROM iam.roles WHERE role_name='consultor'", (),
        ("INSERT INTO iam.roles(role_name,description) "
         "VALUES('consultor','Consulta sin escritura') RETURNING role_id", ()),
    )
    user_id = _id_por(
        cur,
        "SELECT user_id FROM iam.users WHERE username=%s", ("consultor01",),
        ("INSERT INTO iam.users(username,email,full_name,password_hash) "
         "VALUES(%s,%s,%s,%s) RETURNING user_id",
         ("consultor01", "consultor01@agrodecide.co", "Consultor de demostración",
          PH.hash(DEV_PASSWORD))),
    )
    cur.execute("INSERT INTO iam.user_roles(user_id,role_id) VALUES(%s,%s) "
                "ON CONFLICT DO NOTHING", (user_id, rol_id))
    cur.execute("""
        INSERT INTO farm.farm_members(farm_id,user_id,role_id)
        SELECT fm.farm_id,%s,%s
        FROM farm.farm_members fm JOIN iam.users u ON u.user_id=fm.user_id
        WHERE u.username='farmer01'
        ON CONFLICT (farm_id,user_id) DO NOTHING
    """, (user_id, rol_id))


def _completar_sensores_demo(cur):
    """Completa el catálogo para los dispositivos ya sembrados (sin duplicar)."""
    # El seed anterior creaba el dispositivo y su despliegue, pero no el sensor.
    # Solo completamos dispositivos de demostración; no reactivamos sensores retirados.
    cur.execute("""
        INSERT INTO monitor.sensors(device_id,sensor_type_id,installed_at)
        SELECT d.device_id,st.sensor_type_id,MIN(dd.deployed_at)
        FROM monitor.devices d
        JOIN monitor.device_deployments dd ON dd.device_id=d.device_id
        CROSS JOIN monitor.sensor_types st
        WHERE d.device_code = ANY(%s) AND st.sensor_type_name='humedad_suelo'
          AND dd.removed_at IS NULL
          AND NOT EXISTS (SELECT 1 FROM monitor.sensors s WHERE s.device_id=d.device_id)
        GROUP BY d.device_id,st.sensor_type_id
    """, ([f"NODE_{f[0]}" for f in FARMERS],))


def seed(conn):
    """Aplica el seed. Devuelve (creados, existentes)."""
    creados, existentes = [], []
    with conn.cursor() as cur:
        rol_id = _rol_agricultor(cur)
        basicos = _lookup_basicos(cur)
        for username, correo, nombre, cultivos in FARMERS:
            _, creado = _crear_granjero(cur, username, correo, nombre, cultivos, rol_id, basicos)
            (creados if creado else existentes).append(username)
        _crear_consultor(cur)
        _completar_sensores_demo(cur)
    conn.commit()
    return creados, existentes


def main():
    with db.connect() as conn:
        creados, existentes = seed(conn)
    print(f"Granjeros creados:   {creados or '—'}")
    print(f"Ya existían (omitidos): {existentes or '—'}")
    print("Cuentas de demostración preparadas: farmer01 .. farmer05, consultor01")


if __name__ == "__main__":
    main()
