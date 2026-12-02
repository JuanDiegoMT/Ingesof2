# AgroDecide API v2 — Cultivos, cosechas y finanzas

La API v2 se ejecuta de forma independiente de la API de monitoreo existente:

```powershell
python -m agrodecide.v2 --puerto 8001
```

Base URL local: `http://127.0.0.1:8001`

Todas las rutas `/api/v2/*`, excepto `POST /api/v2/auth/login`, requieren:
`Authorization: Bearer <access_token>`

Los tokens v2 usan issuer/audience propios y no son intercambiables con los tokens del prototipo v1.

## Autenticación y fincas

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/v2/auth/login` | Iniciar sesión con `correo` y `contrasena` |
| GET | `/api/v2/auth/me` | Perfil, roles y fincas del usuario |
| GET | `/api/v2/farms` | Fincas del usuario autenticado |
| GET | `/api/v2/farms/{farm_id}` | Detalle de una finca autorizada |
| GET | `/api/v2/farms/{farm_id}/plots` | Parcelas de una finca autorizada |

## Catálogo de cultivos

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/crops` | Catálogo de cultivos y número de variedades |
| GET | `/api/v2/crops/{crop_id}/varieties` | Variedades del cultivo |

El catálogo se lee de `crop.crops` y `crop.crop_varieties`; no se crean catálogos duplicados.

## Ciclos de cultivo

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/farms/{farm_id}/crop-cycles` | Listar ciclos de la finca |
| POST | `/api/v2/farms/{farm_id}/crop-cycles` | Crear un ciclo en una parcela de esa finca |
| GET | `/api/v2/crop-cycles/{cycle_id}` | Consultar un ciclo accesible |
| PATCH | `/api/v2/crop-cycles/{cycle_id}` | Actualizar campos del ciclo |
| DELETE | `/api/v2/crop-cycles/{cycle_id}` | Eliminar si no tiene dependencias que lo impidan |

Ejemplo de creación:

```json
{
  "plot_id": 1,
  "variety_id": 1,
  "planting_date": "2026-12-01",
  "expected_harvest_date": "2027-05-01",
  "planted_area_hectares": 0.25,
  "initial_plant_count": 80,
  "expected_yield_kg": 450
}
```

Campos obligatorios: `plot_id`, `variety_id`, `planting_date`.
Campos opcionales: `expected_harvest_date`, `planted_area_hectares`, `initial_plant_count`, `expected_yield_kg`, `status_id`.

Los cambios parciales admitidos son `expected_harvest_date`, `actual_end_date`, `planted_area_hectares`, `initial_plant_count`, `expected_yield_kg` y `status_id`. No se permite mover un ciclo a otra parcela o cambiar su variedad desde PATCH.

## Cosechas

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/crop-cycles/{cycle_id}/harvests` | Listar cosechas del ciclo |
| POST | `/api/v2/crop-cycles/{cycle_id}/harvests` | Registrar cosecha |
| GET | `/api/v2/harvests/{harvest_id}` | Consultar cosecha |
| PATCH | `/api/v2/harvests/{harvest_id}` | Actualizar cosecha |
| DELETE | `/api/v2/harvests/{harvest_id}` | Eliminar cosecha |

Ejemplo:

```json
{
  "harvest_date": "2027-05-03",
  "gross_weight_kg": 420,
  "rejected_weight_kg": 20,
  "notes": "Primera recolección"
}
```

La base de datos y la API impiden que el peso rechazado supere el peso bruto.

## Finanzas

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/financial-categories` | Consultar categorías |
| GET | `/api/v2/farms/{farm_id}/transactions` | Listar transacciones de la finca |
| POST | `/api/v2/farms/{farm_id}/transactions` | Registrar ingreso o egreso |
| GET | `/api/v2/transactions/{transaction_id}` | Consultar transacción |
| PATCH | `/api/v2/transactions/{transaction_id}` | Actualizar transacción |
| DELETE | `/api/v2/transactions/{transaction_id}` | Eliminar transacción |
| GET | `/api/v2/farms/{farm_id}/financial-summary` | Resumen por moneda |

Ejemplo de egreso:

```json
{
  "category_id": 1,
  "currency_id": 1,
  "transaction_date": "2026-12-01",
  "amount": 25000,
  "description": "Compra de fertilizante",
  "reference_number": "FACT-001"
}
```

Se puede asociar una transacción a un ciclo de cultivo enviando juntos `crop_cycle_id` y `allocated_amount`. La asignación debe ser positiva y no puede superar el monto de la transacción. La restricción transversal de la base de datos sigue siendo la autoridad final para el total de asignaciones.

El resumen no suma monedas distintas entre sí. Si la finca registra varias monedas, los totales globales `income`, `expenses` y `profit` son `null`; `totals_by_currency` presenta cada moneda separadamente.

## Inventario

El inventario utiliza un libro de movimientos. El stock no se modifica directamente: se calcula como entradas menos salidas por producto y bodega. El catálogo de productos es compartido entre fincas, según el esquema actual; las bodegas y sus movimientos sí están aislados por finca.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/inventory/products` | Catálogo global de productos |
| POST | `/api/v2/inventory/products` | Crear producto en el catálogo compartido |
| GET | `/api/v2/inventory/categories` | Categorías de producto |
| GET | `/api/v2/inventory/movement-types` | Tipos de movimiento (entrada/salida) |
| GET | `/api/v2/farms/{farm_id}/warehouses` | Bodegas de una finca |
| POST | `/api/v2/farms/{farm_id}/warehouses` | Crear bodega |
| GET | `/api/v2/farms/{farm_id}/inventory/stock` | Stock disponible por bodega y producto |
| GET | `/api/v2/farms/{farm_id}/warehouses/{warehouse_id}/movements` | Historial de movimientos |
| POST | `/api/v2/farms/{farm_id}/warehouses/{warehouse_id}/movements` | Registrar entrada o salida |
| DELETE | `/api/v2/farms/{farm_id}/warehouses/{warehouse_id}/movements/{movement_id}` | Eliminar movimiento |

Ejemplo de entrada:

```json
{
  "product_id": 1,
  "movement_type_id": 1,
  "quantity": 50,
  "unit_cost": 3000
}
```

Ejemplo de salida:

```json
{
  "product_id": 1,
  "movement_type_id": 2,
  "quantity": 5,
  "field_event_id": 12
}
```

`movement_type_id` debe corresponder a un tipo configurado con dirección `in` o `out`. Las salidas no pueden superar el stock disponible. Si se asocia un evento de campo, este debe pertenecer a la misma finca. El servicio bloquea la fila de bodega durante la escritura para serializar movimientos concurrentes sobre esa bodega; la regla de stock no negativo también permanece en el trigger de PostgreSQL.

Los movimientos guardan cantidad, costo unitario opcional, fecha, usuario creador y evento asociado. El esquema actual no incluye edición de movimientos: se registra un movimiento compensatorio o se elimina un movimiento equivocado cuando las reglas de stock lo permiten.

El seed de desarrollo garantiza los tipos de movimiento `entrada` y `salida` de forma idempotente.

## Seguridad y aislamiento

- Cada consulta o mutación de fincas comprueba `farm.farm_members` usando el `user_id` autenticado.
- La creación de ciclos comprueba que la parcela pertenezca a la finca solicitada.
- Las consultas de ciclos, cosechas y transacciones filtran por membresía de finca.
- No se acepta un `farm_id` suministrado dentro del cuerpo para decidir el propietario.
- IDs, fechas, importes, campos desconocidos y relaciones se validan antes de escribir.
- No se crean tablas ni se ejecutan migraciones para esta fase.

## Pruebas de integración

Con PostgreSQL disponible y las variables `PG*`, `AGRODECIDE_JWT_SECRET` y `AGRODECIDE_DEV_PASSWORD` configuradas:

```powershell
python -m py_compile agrodecide/operaciones_agricolas.py agrodecide/v2.py tests/integracion/test_operaciones_agricolas_v2.py

python -m unittest discover -s tests/integracion -p "test_operaciones_agricolas_v2.py" -v
```

Las pruebas crean registros temporales por la API y los eliminan al terminar. No truncan tablas ni reinician secuencias.
