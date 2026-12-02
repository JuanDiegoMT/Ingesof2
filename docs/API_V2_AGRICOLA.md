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

## Clientes y pagos de ventas

### Clientes

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/farms/{farm_id}/customers` | Listar clientes de la finca |
| POST | `/api/v2/farms/{farm_id}/customers` | Crear cliente |
| GET | `/api/v2/customers/{customer_id}` | Consultar cliente |
| PATCH | `/api/v2/customers/{customer_id}` | Actualizar nombre o contacto |
| DELETE | `/api/v2/customers/{customer_id}` | Eliminar cliente sin ventas históricas |

Un cliente pertenece a una sola finca. Las consultas y modificaciones requieren que el usuario sea miembro de esa finca. No se permite eliminar clientes asociados a ventas; se conserva así la trazabilidad comercial.

### Pagos

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/sales/{sale_id}/payments` | Consultar saldo e historial de pagos |
| POST | `/api/v2/sales/{sale_id}/payments` | Registrar un pago |
| GET | `/api/v2/payments/{payment_id}` | Consultar un pago |

Ejemplo de registro:

```json
{
  "amount": 40000,
  "payment_date": "2026-12-02",
  "payment_method": "bank_transfer",
  "reference": "TRX-2026-001",
  "notes": "Abono inicial"
}
```

Métodos permitidos: `cash`, `bank_transfer`, `mobile_money`, `check`, `other`. La moneda del pago se hereda de la venta; no se acepta una moneda independiente. Los pagos son registros inmutables: esta API no ofrece actualización ni eliminación. Las correcciones requieren un flujo de reversión que deberá implementarse explícitamente.

El saldo pendiente se calcula como total de ítems menos suma de pagos. Cada pago bloquea la fila de venta (`FOR UPDATE`) antes de calcular el saldo e insertar el abono, para evitar que dos solicitudes concurrentes sobrepasen el saldo. Se rechazan pagos superiores al saldo, pagos a ventas canceladas y cambios de moneda cuando ya existen pagos.

El estado de la venta se deriva automáticamente: `registered` sin pagos, `partially_paid` cuando el abono acumulado es menor que el total, y `paid` cuando el saldo llega a cero. El cliente de la API no puede establecer manualmente esos estados. Una venta con pagos no puede eliminarse; tampoco se puede eliminar un cliente con ventas históricas.

## Ventas agrícolas

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/farms/{farm_id}/sales` | Listar ventas de la finca |
| POST | `/api/v2/farms/{farm_id}/sales` | Registrar venta con uno o varios ítems de cosecha |
| GET | `/api/v2/sales/{sale_id}` | Consultar venta |
| PATCH | `/api/v2/sales/{sale_id}` | Actualizar cliente, moneda, fecha o estado |
| DELETE | `/api/v2/sales/{sale_id}` | Eliminar venta y sus ítems |

Ejemplo:

```json
{
  "currency_id": 1,
  "sale_date": "2026-12-01",
  "status": "registered",
  "items": [
    {"harvest_id": 10, "quantity_kg": 25, "unit_price": 4500}
  ]
}
```

El cliente es opcional y, si se indica, debe pertenecer a la misma finca. Cada ítem referencia una cosecha de esa finca. La cantidad vendida no puede superar el peso neto cosechado (peso bruto menos rechazo), descontando las ventas existentes no canceladas. Las filas de cosecha se bloquean con `FOR UPDATE` durante la validación e inserción para serializar ventas concurrentes sobre la misma cosecha.

Estados permitidos: `registered`, `partially_paid`, `paid` y `cancelled`. Cancelar una venta libera la cantidad de cosecha para una venta posterior y las ventas canceladas no se incluyen en la vista de rentabilidad. El total se calcula como la suma de `quantity_kg * unit_price`; no se almacena como dato redundante. No existe todavía un libro de pagos ni registro de abonos: el estado es únicamente un campo de seguimiento comercial.

## Economía de producción y rentabilidad

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/farms/{farm_id}/crop-profitability` | Indicadores de producción y rentabilidad por ciclo de cultivo y moneda |

La respuesta contiene una fila por ciclo y moneda. Si un ciclo aún no tiene ventas ni gastos asignados, aparece una fila con `currency_id` y `currency_code` nulos y valores financieros en cero. Si tiene actividad en varias monedas, se devuelven filas separadas: nunca se suman COP, USD u otras monedas entre sí.

Campos principales por fila:
- `actual_net_yield_kg`: producción neta acumulada (peso bruto menos rechazo).
- `expected_yield_kg`: rendimiento esperado del ciclo, si fue registrado.
- `yield_target_completion_pct`: producción neta como porcentaje del rendimiento esperado; nulo si no existe un objetivo positivo.
- `sales_revenue`: ventas asociadas a cosechas del ciclo en la moneda indicada.
- `allocated_expenses`: asignaciones de transacciones clasificadas como gasto, en la moneda indicada.
- `profit`: ventas menos gastos asignados en esa misma moneda.
- `cost_per_kg`: gastos asignados divididos por producción neta; nulo si no hay gastos asignados o no existe producción neta positiva.

La moneda de los ingresos proviene de `fin.sales.currency_id`. La moneda de los gastos proviene de `fin.financial_transactions.currency_id`; las asignaciones heredan esa moneda porque `fin.transaction_allocations` referencia la transacción. Los gastos sin asignar no se imputan a un ciclo. Los movimientos de inventario tampoco se convierten automáticamente en gasto financiero: para evitar doble conteo, el costo se reconoce aquí cuando existe una transacción financiera asignada al ciclo.

La vista `fin.vw_crop_profitability` conserva sus seis columnas originales y agrega `currency_id` y `currency_code`. Como puede devolver varias filas por ciclo, los consumidores deben identificar cada resultado por `(crop_cycle_id, currency_id)`, no solo por `crop_cycle_id`.

## Actividades agrícolas y tareas

Las actividades son eventos realizados en una parcela y opcionalmente asociados a un ciclo de cultivo. Las tareas son trabajo planificado que puede asignarse a un usuario que pertenezca a la misma finca.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v2/activity-types` | Catálogo de tipos de actividad |
| GET | `/api/v2/task-statuses` | Catálogo de estados de tarea |
| GET | `/api/v2/farms/{farm_id}/activities` | Historial de actividades de la finca |
| POST | `/api/v2/farms/{farm_id}/activities` | Registrar actividad |
| GET | `/api/v2/activities/{event_id}` | Consultar actividad |
| PATCH | `/api/v2/activities/{event_id}` | Actualizar tipo, etapa, fechas, cantidad o notas |
| DELETE | `/api/v2/activities/{event_id}` | Eliminar actividad sin movimientos de inventario asociados |
| GET | `/api/v2/farms/{farm_id}/tasks` | Listar tareas de la finca |
| POST | `/api/v2/farms/{farm_id}/tasks` | Crear tarea para un ciclo de cultivo |
| GET | `/api/v2/tasks/{task_id}` | Consultar tarea |
| PATCH | `/api/v2/tasks/{task_id}` | Actualizar asignación, estado, fechas o descripción |
| DELETE | `/api/v2/tasks/{task_id}` | Eliminar tarea |

Ejemplo de actividad:

```json
{
  "plot_id": 1,
  "crop_cycle_id": 1,
  "event_type_id": 2,
  "start_datetime": "2026-12-03T07:00:00-05:00",
  "end_datetime": "2026-12-03T08:00:00-05:00",
  "amount": 12.5,
  "notes": "Aplicación registrada en el lote"
}
```

La parcela debe pertenecer a la finca autenticada y, si se informa `crop_cycle_id`, ese ciclo debe pertenecer a la misma parcela. El tipo de evento y la etapa fenológica deben existir en sus catálogos. Las fechas deben ser ISO-8601 con zona horaria explícita (por ejemplo, `-05:00` o `Z`) y se validan para que el final no preceda al inicio.

Ejemplo de tarea:

```json
{
  "crop_cycle_id": 1,
  "event_type_id": 2,
  "assigned_user_id": 1,
  "description": "Aplicar fertilizante al lote",
  "scheduled_at": "2026-12-03T07:00:00-05:00",
  "status_id": 1
}
```

La tarea debe pertenecer a un ciclo de la finca. El usuario asignado, cuando se indica, debe ser miembro de esa misma finca. Los identificadores de parcela y ciclo no se pueden cambiar mediante PATCH.

Los movimientos de inventario pueden referenciar `field_event_id`, lo que permite trazar el consumo de insumos hasta una actividad. Si una actividad ya tiene movimientos de inventario asociados, la API rechaza su eliminación para no perder esa relación de auditoría. Los costos monetarios siguen registrándose en el módulo financiero y se asignan al ciclo mediante `fin.transaction_allocations`; no se inventa una columna de costo en `ops.field_events`.

Los catálogos de tipos de evento y estados de tarea se inicializan con `database/seeds/reference_data.sql`.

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
