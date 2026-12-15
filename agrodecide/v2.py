"""Servidor WSGI independiente para la API agrícola v2.

Arranque:
  python -m agrodecide.v2 --puerto 8001

No modifica ni reemplaza las rutas existentes de /api/v1.
"""
import argparse
import json
import logging
import os
import re
from urllib.parse import parse_qs
from http import HTTPStatus
from wsgiref.simple_server import make_server

import psycopg

from backend.db import dsn
from .dominio import ErrorAPI
from .identidad_agricola import IdentidadAgricola, TokensAgricolas
from .seguridad import crear_hash_argon2
from .operaciones_agricolas import OperacionesAgricolas
from .inventario_agricola import InventarioAgricola
from .actividades_agricolas import ActividadesAgricolas
from .mercado_csv import MercadoCSV
from .iot_crud import handle as handle_iot
from .ai_handler import AIHandler


AI_RETRIEVE_ROUTE = "/api/v2/ai/retrieve"
AI_QUESTIONS_ROUTE = "/api/v2/ai/questions"
AI_QUESTION_ROUTE = re.compile(r"^/api/v2/ai/questions/([1-9][0-9]*)$")
FARM_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)(?:/(plots|crop-cycles|transactions|sales|customers|financial-summary|crop-profitability))?$")
CROP_VARIETIES_ROUTE = re.compile(r"^/api/v2/crops/([1-9][0-9]*)/varieties$")
CYCLE_ROUTE = re.compile(r"^/api/v2/crop-cycles/([1-9][0-9]*)(?:/(harvests))?$")
HARVEST_ROUTE = re.compile(r"^/api/v2/harvests/([1-9][0-9]*)$")
TRANSACTION_ROUTE = re.compile(r"^/api/v2/transactions/([1-9][0-9]*)$")
SALE_ROUTE = re.compile(r"^/api/v2/sales/([1-9][0-9]*)$")
CUSTOMER_ROUTE = re.compile(r"^/api/v2/customers/([1-9][0-9]*)$")
SALE_PAYMENTS_ROUTE = re.compile(r"^/api/v2/sales/([1-9][0-9]*)/payments$")
PAYMENT_ROUTE = re.compile(r"^/api/v2/payments/([1-9][0-9]*)$")
CROP_ROUTE = re.compile(r"^/api/v2/crops$")
FINANCIAL_CATEGORIES_ROUTE = "/api/v2/financial-categories"
INVENTORY_PRODUCTS_ROUTE = "/api/v2/inventory/products"
INVENTORY_CATEGORIES_ROUTE = "/api/v2/inventory/categories"
INVENTORY_MOVEMENT_TYPES_ROUTE = "/api/v2/inventory/movement-types"
INVENTORY_FARM_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)/(warehouses|inventory/stock)$")
INVENTORY_MOVEMENTS_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)/warehouses/([1-9][0-9]*)/movements(?:/([1-9][0-9]*))?$")
ACTIVITY_FARM_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)/(activities|tasks)$")
ACTIVITY_ROUTE = re.compile(r"^/api/v2/activities/([1-9][0-9]*)$")
TASK_ROUTE = re.compile(r"^/api/v2/tasks/([1-9][0-9]*)$")
ACTIVITY_TYPES_ROUTE = "/api/v2/activity-types"
TASK_STATUSES_ROUTE = "/api/v2/task-statuses"
FARM_SENSORS_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)/sensors$")
FARM_SENSOR_OBSERVATIONS_ROUTE = re.compile(r"^/api/v2/farms/([1-9][0-9]*)/sensors/([1-9][0-9]*)/observations$")
MAX_BODY = 16_384


class ControladorAgricolaHTTP:
    def __init__(self, identidad, database_dsn):
        self.identidad = identidad
        self.database_dsn = database_dsn
        self.operaciones = OperacionesAgricolas(database_dsn)
        self.inventario = InventarioAgricola(database_dsn)
        self.actividades = ActividadesAgricolas(database_dsn)
        self.mercado = MercadoCSV()
        self.ai = AIHandler(database_dsn)

    @staticmethod
    def _json_body(env):
        if env.get("CONTENT_TYPE", "").partition(";")[0].strip().lower() != "application/json":
            raise ErrorAPI(400, "content_type_invalido", "Se requiere Content-Type application/json.")
        raw_length = env.get("CONTENT_LENGTH", "")
        if not raw_length.isdigit() or not 1 <= int(raw_length) <= MAX_BODY:
            raise ErrorAPI(400, "cuerpo_invalido", "El cuerpo JSON está vacío o excede el límite.")
        try:
            payload = json.loads(env["wsgi.input"].read(int(raw_length)).decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError):
            raise ErrorAPI(400, "json_invalido", "El cuerpo debe contener JSON UTF-8 válido.") from None
        if not isinstance(payload, dict):
            raise ErrorAPI(400, "json_invalido", "El cuerpo debe ser un objeto JSON.")
        return payload

    @staticmethod
    def _response(start_response, status, payload=None):
        body = b"" if payload is None else json.dumps(
            payload, ensure_ascii=False, default=str
        ).encode("utf-8")
        headers = [
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Content-Length", str(len(body))),
        ]
        if payload is not None:
            headers.append(("Content-Type", "application/json; charset=utf-8"))
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [body]

    def _farms(self, user):
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT f.farm_id, f.farm_name, f.description, f.location_id,
                       fm.role_id, r.role_name, fm.joined_at
                FROM farm.farm_members fm
                JOIN farm.farms f ON f.farm_id = fm.farm_id
                LEFT JOIN iam.roles r ON r.role_id = fm.role_id
                WHERE fm.user_id = %s
                ORDER BY f.farm_id
                """,
                (user["user_id"],),
            )
            rows = cur.fetchall()
        return [{
            "farm_id": row[0],
            "farm_name": row[1],
            "description": row[2],
            "location_id": row[3],
            "membership_role_id": row[4],
            "membership_role": row[5],
            "joined_at": row[6],
        } for row in rows]

    def _farm_detail(self, user, farm_id):
        self.identidad.exigir_acceso_finca(user, farm_id)
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT f.farm_id, f.farm_name, f.description, f.location_id,
                       l.country, l.administrative_region, l.municipality,
                       l.location_name, l.latitude, l.longitude, l.timezone
                FROM farm.farms f
                LEFT JOIN farm.locations l ON l.location_id = f.location_id
                WHERE f.farm_id = %s
                """,
                (farm_id,),
            )
            row = cur.fetchone()
        if row is None:
            raise ErrorAPI(404, "finca_no_encontrada", "La finca solicitada no existe.")
        return {
            "farm_id": row[0], "farm_name": row[1], "description": row[2],
            "location_id": row[3], "country": row[4],
            "administrative_region": row[5], "municipality": row[6],
            "location_name": row[7], "latitude": row[8],
            "longitude": row[9], "timezone": row[10],
        }

    def _plots(self, user, farm_id):
        self.identidad.exigir_acceso_finca(user, farm_id)
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT plot_id, farm_id, plot_code, plot_name, area_hectares,
                       latitude, longitude, is_active
                FROM farm.plots
                WHERE farm_id = %s
                ORDER BY plot_id
                """,
                (farm_id,),
            )
            rows = cur.fetchall()
        return [{
            "plot_id": row[0], "farm_id": row[1], "plot_code": row[2],
            "plot_name": row[3], "area_hectares": row[4],
            "latitude": row[5], "longitude": row[6], "is_active": row[7],
        } for row in rows]

    def _farm_sensors(self, user, farm_id):
        self.identidad.exigir_acceso_finca(user, farm_id)
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT ON (s.sensor_id)
                    s.sensor_id, d.device_id, d.device_code, d.device_name,
                    s.sensor_serial, st.sensor_type_name, u.unit_symbol,
                    dd.deployment_id, dd.plot_id, p.plot_code, p.plot_name,
                    dd.sensor_depth_cm, dd.deployed_at,
                    latest.observed_at, latest.soil_moisture_vwc_pct,
                    latest.soil_temperature_c, latest.soil_ph_calibrated
                FROM monitor.sensors s
                JOIN monitor.devices d ON d.device_id=s.device_id
                JOIN monitor.sensor_types st ON st.sensor_type_id=s.sensor_type_id
                LEFT JOIN monitor.units u ON u.unit_id=st.unit_id
                JOIN monitor.device_deployments dd ON dd.device_id=d.device_id
                JOIN farm.plots p ON p.plot_id=dd.plot_id
                LEFT JOIN LATERAL (
                    SELECT o.observed_at, o.soil_moisture_vwc_pct,
                           o.soil_temperature_c, o.soil_ph_calibrated
                    FROM iot.iot_observations o
                    WHERE o.deployment_id=dd.deployment_id
                    ORDER BY o.observed_at DESC LIMIT 1
                ) latest ON TRUE
                WHERE p.farm_id=%s AND dd.removed_at IS NULL
                  AND (s.removed_at IS NULL OR s.removed_at > now())
                ORDER BY s.sensor_id, dd.deployed_at DESC NULLS LAST
            """, (farm_id,))
            rows=cur.fetchall()
        keys=("sensor_id","device_id","device_code","device_name","sensor_serial",
              "sensor_type","unit_symbol","deployment_id","plot_id","plot_code",
              "plot_name","depth_cm","deployed_at","last_observed_at",
              "soil_moisture_vwc_pct","soil_temperature_c","soil_ph_calibrated")
        return [dict(zip(keys,row)) for row in rows]

    def _sensor_observations(self, user, farm_id, sensor_id, limit):
        self.identidad.exigir_acceso_finca(user, farm_id)
        if not 1 <= limit <= 500:
            raise ErrorAPI(400, "limite_invalido", "limit debe estar entre 1 y 500.")
        with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT o.observation_id,o.observed_at,o.soil_moisture_vwc_pct,
                       o.soil_temperature_c,o.soil_ph_calibrated,pm.battery_voltage_v
                FROM monitor.sensors s
                JOIN monitor.device_deployments dd ON dd.device_id=s.device_id
                JOIN farm.plots p ON p.plot_id=dd.plot_id
                JOIN iot.iot_observations o ON o.deployment_id=dd.deployment_id
                LEFT JOIN iot.power_measurements pm ON pm.observation_id=o.observation_id
                WHERE s.sensor_id=%s AND p.farm_id=%s AND dd.removed_at IS NULL
                ORDER BY o.observed_at DESC LIMIT %s
            """, (sensor_id,farm_id,limit))
            rows=cur.fetchall()
        if not rows:
            with psycopg.connect(self.database_dsn) as conn, conn.cursor() as cur:
                cur.execute("""
                    SELECT 1 FROM monitor.sensors s
                    JOIN monitor.device_deployments dd ON dd.device_id=s.device_id
                    JOIN farm.plots p ON p.plot_id=dd.plot_id
                    WHERE s.sensor_id=%s AND p.farm_id=%s
                """,(sensor_id,farm_id))
                if cur.fetchone() is None:
                    raise ErrorAPI(404,"sensor_no_encontrado","El sensor no existe o no pertenece a esta finca.")
        keys=("observation_id","observed_at","soil_moisture_vwc_pct",
              "soil_temperature_c","soil_ph_calibrated","battery_voltage_v")
        return [dict(zip(keys,row)) for row in rows]

    def __call__(self, env, start_response):
        method = env.get("REQUEST_METHOD", "GET")
        path = env.get("PATH_INFO", "")
        origin = env.get("HTTP_ORIGIN", "")
        allowed_origins = {
            item.strip()
            for item in os.environ.get(
                "AGRODECIDE_V2_CORS_ORIGINS",
                "http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:8082,http://localhost:8082",
            ).split(",")
            if item.strip()
        }
        original_start_response = start_response

        def cors_start_response(status, headers, exc_info=None):
            response_headers = list(headers)
            if origin and origin in allowed_origins:
                response_headers.extend([
                    ("Access-Control-Allow-Origin", origin),
                    ("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS"),
                    ("Access-Control-Allow-Headers", "Authorization, Content-Type"),
                    ("Access-Control-Max-Age", "600"),
                    ("Vary", "Origin"),
                ])
            return original_start_response(status, response_headers, exc_info)

        start_response = cors_start_response
        try:
            # Endpoint de salud para Docker/CI: responde 200 sin autenticación
            # ni restricción de origen (Laboratorio 8).
            if path == "/api/v1/salud" and method == "GET":
                return self._response(start_response, 200,
                                      {"estado": "saludable", "servicio": "AgroDecide API"})
            if origin and origin not in allowed_origins:
                raise ErrorAPI(403, "origen_no_permitido", "El origen del cliente no está autorizado.")
            if method == "OPTIONS" and path.startswith("/api/v2/"):
                return self._response(start_response, 204)
            if path == "/api/v2/auth/login" and method == "POST":
                return self._response(start_response, 200,
                                      self.identidad.iniciar_sesion(self._json_body(env)))
            if path == "/api/v2/auth/me" and method == "GET":
                user = self.identidad.autenticar(env.get("HTTP_AUTHORIZATION", ""))
                return self._response(start_response, 200, user)
            if path == "/api/v2/farms" and method == "GET":
                user = self.identidad.autenticar(env.get("HTTP_AUTHORIZATION", ""))
                return self._response(start_response, 200, {"items": self._farms(user)})
            # Todo el dominio agrícola requiere identidad autenticada.
            user = None
            if path.startswith("/api/v2/") and not (path == "/api/v2/auth/login" and method == "POST"):
                user = self.identidad.autenticar(env.get("HTTP_AUTHORIZATION", ""))

            if user is not None:
                # Autorización central: antes de cualquier handler que modifique datos.
                # Login y preflight ya fueron atendidos arriba; la pertenencia a la
                # finca se sigue validando en los handlers de cada recurso.
                if method not in ("GET", "HEAD", "OPTIONS"):
                    self.identidad.exigir_escritura(user)
                iot_result = handle_iot(self, user, env, method, path)
                if iot_result is not None:
                    return self._response(start_response, *iot_result)

            if path == "/api/v2/market/products" and method == "GET":
                return self._response(start_response, 200, {"items": self.mercado.productos()})
            if path == "/api/v2/market/prices" and method == "GET":
                query = parse_qs(env.get("QUERY_STRING", ""), keep_blank_values=False)
                try:
                    limit = int(query.get("limit", ["100"])[0])
                except (TypeError, ValueError):
                    raise ErrorAPI(400, "limite_invalido", "limit debe ser un entero.")
                try:
                    result = self.mercado.consultar(
                        product=query.get("product", [None])[0],
                        start_date=query.get("from", [None])[0],
                        end_date=query.get("to", [None])[0],
                        limit=limit,
                    )
                except ValueError as error:
                    raise ErrorAPI(400, "filtro_mercado_invalido", str(error)) from None
                return self._response(start_response, 200, result)

            match = FARM_SENSORS_ROUTE.fullmatch(path)
            if match and method == "GET":
                return self._response(start_response, 200, {
                    "items": self._farm_sensors(user, int(match.group(1)))
                })
            match = FARM_SENSOR_OBSERVATIONS_ROUTE.fullmatch(path)
            if match and method == "GET":
                query = parse_qs(env.get("QUERY_STRING", ""))
                try:
                    limit = int(query.get("limit", ["100"])[0])
                except (TypeError, ValueError):
                    raise ErrorAPI(400, "limite_invalido", "limit debe ser un entero.")
                return self._response(start_response, 200, {
                    "items": self._sensor_observations(user, int(match.group(1)), int(match.group(2)), limit)
                })

            if path == "/api/v2/crops" and method == "GET":
                return self._response(start_response, 200, {"items": self.operaciones.cultivos()})
            match = CROP_VARIETIES_ROUTE.fullmatch(path)
            if match and method == "GET":
                return self._response(start_response, 200, {
                    "items": self.operaciones.variedades(int(match.group(1)))
                })
            if path == FINANCIAL_CATEGORIES_ROUTE and method == "GET":
                return self._response(start_response, 200, {
                    "items": self.operaciones.categorias_financeiras()
                })

            if path == ACTIVITY_TYPES_ROUTE and method == "GET":
                return self._response(start_response, 200, {
                    "items": self.actividades.tipos_evento()
                })
            if path == TASK_STATUSES_ROUTE and method == "GET":
                return self._response(start_response, 200, {
                    "items": self.actividades.estados_tarea()
                })

            match = ACTIVITY_FARM_ROUTE.fullmatch(path)
            if match:
                farm_id, resource = int(match.group(1)), match.group(2)
                if resource == "activities":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.actividades.listar_eventos(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.actividades.crear_evento(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "tasks":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.actividades.listar_tareas(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.actividades.crear_tarea(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)

            match = ACTIVITY_ROUTE.fullmatch(path)
            if match:
                event_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.actividades.obtener_evento(user["user_id"], event_id))
                if method in ("PATCH", "PUT"):
                    result = self.actividades.actualizar_evento(
                        user["user_id"], event_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.actividades.eliminar_evento(user["user_id"], event_id))

            match = TASK_ROUTE.fullmatch(path)
            if match:
                task_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.actividades.obtener_tarea(user["user_id"], task_id))
                if method in ("PATCH", "PUT"):
                    result = self.actividades.actualizar_tarea(
                        user["user_id"], task_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.actividades.eliminar_tarea(user["user_id"], task_id))

            if path == INVENTORY_PRODUCTS_ROUTE and method == "GET":
                return self._response(start_response, 200, {"items": self.inventario.productos()})
            if path == INVENTORY_PRODUCTS_ROUTE and method == "POST":
                result = self.inventario.crear_producto(self._json_body(env))
                return self._response(start_response, 201, result)
            if path == INVENTORY_CATEGORIES_ROUTE and method == "GET":
                return self._response(start_response, 200, {"items": self.inventario.categorias()})
            if path == INVENTORY_MOVEMENT_TYPES_ROUTE and method == "GET":
                return self._response(start_response, 200, {"items": self.inventario.tipos_movimiento()})

            match = INVENTORY_FARM_ROUTE.fullmatch(path)
            if match:
                farm_id, resource = int(match.group(1)), match.group(2)
                if resource == "warehouses":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.inventario.bodegas(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.inventario.crear_bodega(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "inventory/stock" and method == "GET":
                    return self._response(start_response, 200, {
                        "items": self.inventario.stock(user["user_id"], farm_id)
                    })

            match = INVENTORY_MOVEMENTS_ROUTE.fullmatch(path)
            if match:
                farm_id, warehouse_id, movement_id = map(
                    lambda value: int(value) if value is not None else None, match.groups()
                )
                if movement_id is not None and method == "DELETE":
                    return self._response(start_response, 200,
                        self.inventario.eliminar_movimiento(
                            user["user_id"], farm_id, warehouse_id, movement_id
                        ))
                if movement_id is None and method == "GET":
                    return self._response(start_response, 200, {
                        "items": self.inventario.movimientos(user["user_id"], farm_id, warehouse_id)
                    })
                if movement_id is None and method == "POST":
                    result = self.inventario.crear_movimiento(
                        user["user_id"], farm_id, warehouse_id, self._json_body(env)
                    )
                    return self._response(start_response, 201, result)

            match = FARM_ROUTE.fullmatch(path)
            if match:
                farm_id = int(match.group(1))
                resource = match.group(2)
                if resource is None and method == "GET":
                    return self._response(start_response, 200, self._farm_detail(user, farm_id))
                if resource == "plots" and method == "GET":
                    return self._response(start_response, 200, {"items": self._plots(user, farm_id)})
                if resource == "crop-cycles":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.operaciones.listar_ciclos(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.operaciones.crear_ciclo(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "transactions":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.operaciones.listar_transacciones(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.operaciones.crear_transaccion(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "sales":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.operaciones.listar_ventas(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.operaciones.crear_venta(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "customers":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.operaciones.listar_clientes(user["user_id"], farm_id)
                        })
                    if method == "POST":
                        result = self.operaciones.crear_cliente(
                            user["user_id"], farm_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                if resource == "financial-summary" and method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.resumen_financiero(user["user_id"], farm_id))
                if resource == "crop-profitability" and method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.rentabilidad_cultivos(user["user_id"], farm_id))

            match = CYCLE_ROUTE.fullmatch(path)
            if match:
                cycle_id = int(match.group(1))
                child = match.group(2)
                if child == "harvests":
                    if method == "GET":
                        return self._response(start_response, 200, {
                            "items": self.operaciones.listar_cosechas(user["user_id"], cycle_id)
                        })
                    if method == "POST":
                        result = self.operaciones.crear_cosecha(
                            user["user_id"], cycle_id, self._json_body(env)
                        )
                        return self._response(start_response, 201, result)
                else:
                    if method == "GET":
                        return self._response(start_response, 200,
                            self.operaciones.obtener_ciclo(user["user_id"], cycle_id))
                    if method in ("PATCH", "PUT"):
                        result = self.operaciones.actualizar_ciclo(
                            user["user_id"], cycle_id, self._json_body(env)
                        )
                        return self._response(start_response, 200, result)
                    if method == "DELETE":
                        return self._response(start_response, 200,
                            self.operaciones.eliminar_ciclo(user["user_id"], cycle_id))

            match = HARVEST_ROUTE.fullmatch(path)
            if match:
                harvest_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.obtener_cosecha(user["user_id"], harvest_id))
                if method in ("PATCH", "PUT"):
                    result = self.operaciones.actualizar_cosecha(
                        user["user_id"], harvest_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.operaciones.eliminar_cosecha(user["user_id"], harvest_id))

            match = SALE_PAYMENTS_ROUTE.fullmatch(path)
            if match:
                sale_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.listar_pagos(user["user_id"], sale_id))
                if method == "POST":
                    result = self.operaciones.registrar_pago(
                        user["user_id"], sale_id, self._json_body(env)
                    )
                    return self._response(start_response, 201, result)

            match = CUSTOMER_ROUTE.fullmatch(path)
            if match:
                customer_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.obtener_cliente(user["user_id"], customer_id))
                if method in ("PATCH", "PUT"):
                    result = self.operaciones.actualizar_cliente(
                        user["user_id"], customer_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.operaciones.eliminar_cliente(user["user_id"], customer_id))

            match = PAYMENT_ROUTE.fullmatch(path)
            if match and method == "GET":
                return self._response(start_response, 200,
                    self.operaciones.obtener_pago(user["user_id"], int(match.group(1))))

            match = SALE_ROUTE.fullmatch(path)
            if match:
                sale_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.obtener_venta(user["user_id"], sale_id))
                if method in ("PATCH", "PUT"):
                    result = self.operaciones.actualizar_venta(
                        user["user_id"], sale_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.operaciones.eliminar_venta(user["user_id"], sale_id))

            match = TRANSACTION_ROUTE.fullmatch(path)
            if match:
                transaction_id = int(match.group(1))
                if method == "GET":
                    return self._response(start_response, 200,
                        self.operaciones.obtener_transaccion(user["user_id"], transaction_id))
                if method in ("PATCH", "PUT"):
                    result = self.operaciones.actualizar_transaccion(
                        user["user_id"], transaction_id, self._json_body(env)
                    )
                    return self._response(start_response, 200, result)
                if method == "DELETE":
                    return self._response(start_response, 200,
                        self.operaciones.eliminar_transaccion(user["user_id"], transaction_id))

            if path.startswith("/api/v2/ai/"):
                user = self.identidad.autenticar(env.get("HTTP_AUTHORIZATION", ""))
                self.identidad.autorizar(user, "agricultor")
                # POST /api/v2/ai/retrieve
                if path == AI_RETRIEVE_ROUTE and method == "POST":
                    result = self.ai.handle_retrieve(self._json_body(env), user)
                    return self._response(start_response, 200, result)
                # POST /api/v2/ai/questions
                if path == AI_QUESTIONS_ROUTE and method == "POST":
                    result = self.ai.handle_create_question(self._json_body(env), user)
                    return self._response(start_response, 201, result)
                # GET /api/v2/ai/questions/{id}
                match = AI_QUESTION_ROUTE.fullmatch(path)
                if match and method == "GET":
                    req_id = int(match.group(1))
                    result = self.ai.handle_get_question(req_id, user)
                    if result is None:
                        raise ErrorAPI(404, "pregunta_no_encontrada", "Pregunta no encontrada.")
                    return self._response(start_response, 200, result)
                raise ErrorAPI(404, "ruta_inexistente", "La ruta AI solicitada no existe.")

            if path.startswith("/api/v2/"):
                raise ErrorAPI(404, "ruta_inexistente", "La ruta agrícola solicitada no existe.")
            raise ErrorAPI(404, "ruta_inexistente", "La ruta solicitada no existe.")
        except ErrorAPI as error:
            headers = [("WWW-Authenticate", "Bearer")] if error.estado == 401 else None
            body = json.dumps(
                {"error": {"codigo": error.codigo, "mensaje": str(error)}},
                ensure_ascii=False,
            ).encode("utf-8")
            response_headers = [
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ]
            if headers:
                response_headers.extend(headers)
            start_response(f"{error.estado} {HTTPStatus(error.estado).phrase}", response_headers)
            return [body]
        except psycopg.Error:
            logging.exception("Error PostgreSQL en API agrícola")
            return self._response(start_response, 500, {
                "error": {"codigo": "error_interno", "mensaje": "No se pudo atender la solicitud."}
            })
        except Exception:
            logging.exception("Error interno en API agrícola")
            return self._response(start_response, 500, {
                "error": {"codigo": "error_interno", "mensaje": "No se pudo atender la solicitud."}
            })


def crear_app():
    secret = os.environ.get("AGRODECIDE_JWT_SECRET", "")
    database_dsn = dsn()
    identidad = IdentidadAgricola(database_dsn, crear_hash_argon2(),
                                  TokensAgricolas(secret))
    return ControladorAgricolaHTTP(identidad, database_dsn)


def main():
    parser = argparse.ArgumentParser(description="API agrícola AgroDecide v2")
    parser.add_argument("--puerto", type=int, default=8001)
    args = parser.parse_args()
    app = crear_app()
    with make_server("127.0.0.1", args.puerto, app) as server:
        print(f"API agrícola disponible en http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
