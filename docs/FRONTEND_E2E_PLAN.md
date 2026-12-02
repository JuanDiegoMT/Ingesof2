# Plan de integración frontend–API y pruebas E2E

## Diagnóstico del cliente actual

El `frontend/index.html` existente carga `frontend/js/config.js`, `api.js`, `auth.js`, `repositorio.js`, `sensores.js`, `estados.js` y `app.js`. Su interfaz muestra login, sensores y creación de sensores. No contiene todavía las vistas agrícolas descritas por la API v2.

No se debe reemplazar ni eliminar el flujo de monitoreo existente. La integración agrícola debe añadirse como una sección/aplicación diferenciada o como una evolución explícita del frontend.

## Contrato de integración

- API agrícola local: `http://127.0.0.1:8001`.
- Inicio: `python -m agrodecide.v2 --puerto 8001`.
- Login: `POST /api/v2/auth/login`, JSON con `correo` y `contrasena`.
- En las demás rutas agrícolas: `Authorization: Bearer <access_token>`.
- Perfil: `GET /api/v2/auth/me`.
- Fincas: `GET /api/v2/farms`.
- No reutilizar el token de la API v1; los tokens v2 tienen issuer/audience propios.
- El frontend nunca debe conectarse directamente a PostgreSQL ni almacenar credenciales de base de datos.

## Flujo funcional E2E a implementar

### 1. Acceso y aislamiento

1. Abrir la aplicación y mostrar el formulario de acceso.
2. Iniciar sesión con farmer01.
3. Consultar el perfil y las fincas autorizadas.
4. Mostrar solo la finca de farmer01.
5. Cerrar sesión y eliminar el token de la sesión del navegador.
6. Iniciar sesión con farmer02 y verificar que no se conservó el estado de farmer01.

Criterios:
- Credenciales incorrectas muestran un error comprensible sin filtrar detalles internos.
- Rutas protegidas sin token redirigen al login o muestran sesión expirada.
- Un usuario no puede abrir una finca de otro agricultor modificando el ID en la URL.

### 2. Parcela y ciclo de cultivo

1. Seleccionar finca y consultar sus parcelas.
2. Consultar el catálogo de cultivos y variedades.
3. Crear un ciclo en una parcela autorizada.
4. Ver el ciclo en la lista y abrir su detalle.
5. Editar campos permitidos y comprobar persistencia al recargar.

Validar que el formulario exige cultivo/variedad, parcela y fecha de siembra; no permitir seleccionar una parcela de otra finca.

### 3. Cosecha

1. Abrir un ciclo.
2. Registrar una cosecha con peso bruto y rechazado.
3. Ver el peso neto calculado/mostrado según la respuesta de API.
4. Intentar registrar peso rechazado mayor que peso bruto y presentar el error de validación.
5. Editar y volver a consultar la cosecha.

### 4. Egresos, ingresos y rentabilidad

1. Consultar categorías financieras.
2. Registrar un egreso en COP asociado a un ciclo.
3. Registrar un ingreso en COP.
4. Consultar el resumen de finca y el detalle del ciclo.
5. Registrar una transacción en USD y confirmar que la UI muestra subtotales por moneda, sin sumar COP y USD.
6. Comprobar que los valores siguen iguales después de cerrar sesión y volver a entrar.

### 5. Clientes, ventas y pagos

1. Crear un cliente dentro de la finca.
2. Crear una venta con uno o más ítems de cosecha.
3. Registrar un pago parcial.
4. Mostrar valor de venta, total pagado, saldo y estado.
5. Registrar un segundo pago y verificar el saldo actualizado.
6. Confirmar que el historial de pagos es de solo lectura desde la UI; no ofrecer eliminación/edición de pagos inmutables.
7. Intentar consultar un cliente/venta de otra finca y comprobar que no se filtra información.

### 6. Actividades, tareas e inventario

1. Consultar tipos de actividad y estados de tarea.
2. Crear actividad y tarea asociadas a la finca/ciclo.
3. Crear o seleccionar bodega y consultar stock.
4. Registrar movimiento de entrada y luego salida.
5. Verificar actualización del stock y el historial de movimientos.
6. Probar rechazo de salida superior al stock disponible y acceso cruzado entre fincas.

## Pruebas automatizadas recomendadas

Implementar con Playwright (o la herramienta E2E ya adoptada por el frontend, si existe):

- `auth.spec`: login válido/inválido, logout, expiración de token.
- `farm-isolation.spec`: farmer01/farmer02 no comparten fincas, parcelas, clientes, ventas ni bodegas.
- `crop-cycle-harvest.spec`: CRUD de ciclos y cosechas, validaciones.
- `finance-profitability.spec`: egresos/ingresos, asignación al ciclo y monedas separadas.
- `sales-payments.spec`: venta, pagos parciales, saldo, trazabilidad.
- `activities-inventory.spec`: actividades, tareas, movimientos y stock.

## Datos y seguridad de las pruebas

- Usar exclusivamente los cinco usuarios sintéticos del seed y datos identificados como E2E.
- No ejecutar pruebas destructivas sobre información real.
- Cada prueba debe crear datos propios con una referencia única y limpiar solo esos fixtures.
- La limpieza de base de datos se ejecuta fuera del navegador, con credencial de test/migración; la aplicación conserva el rol limitado `agro`.
- No registrar contraseñas, tokens ni cadenas DSN en capturas, logs o artefactos de CI.

## Definition of Done

- El usuario completa el flujo agrícola de principio a fin desde la UI.
- Las pantallas muestran errores de validación y de autorización sin filtrar trazas.
- El aislamiento se verifica con dos cuentas diferentes.
- Los totales financieros conservan moneda y precisión decimal.
- Las pruebas E2E corren desde un entorno limpio y publican un reporte.
- El flujo de sensores existente continúa funcionando.
