# Validación de flujos con breakpoints — AgroDecide P2

Sesión de depuración de punta a punta: el backend corre en modo debug en VS Code
y el cliente en Chrome con DevTools (pestaña *Sources*), de modo que una sola
acción del usuario se sigue desde la interfaz hasta el repositorio.

## Entorno

- **Backend:** VS Code con la extensión Python (debugpy), configuración
  *Backend: servir en modo debug* de [`.vscode/launch.json`](../.vscode/launch.json),
  que lee las variables de un `.env` local (no versionado).
- **Cliente:** Chrome DevTools → *Sources* → `127.0.0.1:8080/js/…`.
- **Datos:** base SQLite desechable, una cuenta administradora creada por CLI y
  una cuenta agricultora registrada desde el cliente. Los tokens y contraseñas no
  aparecen en las capturas.
- **Condicional / logpoint:** clic derecho sobre el número de línea →
  *Add conditional breakpoint…* o *Add logpoint…* (igual en VS Code y DevTools).
- En cada parada se revisan *Variables* (*Scope* en DevTools) y *Call Stack*, y se
  avanza con *Step Over* (F10) o se entra con *Step Into* (F11).

## Tabla de puntos de validación

Líneas referidas al commit etiquetado como `v0.2.0`.

| # | Flujo | Capa | Ubicación | Tipo | Qué se verifica (valor esperado) | Valor observado |
|---|---|---|---|---|---|---|
| 1 | Login | Cliente · vista | `frontend/js/app.js:32` | Normal | La vista delega en `AuthService`; `correo` = cuenta de prueba | `[COMPLETAR]` |
| 2 | Login | Cliente · HTTP | `frontend/js/api.js:37` | **Logpoint** ``` `${metodo} ${ruta} token=${!!this._token}` ``` | El login sale con `token=false` y la petición siguiente (`GET /api/v1/sensores…`) con `token=true` | `[COMPLETAR: copiar las dos líneas de la consola]` |
| 3 | Login | Backend · controlador | `agrodecide/http.py:70` | Normal | `ruta` = `/api/v1/auth/login`, `metodo` = `POST` | `[COMPLETAR]` |
| 4 | Login | Backend · caso de uso | `agrodecide/aplicacion.py:22` | Normal | `usuario["rol"]` = `administrador`; `usuario["id"]` > 0 | `[COMPLETAR]` |
| 5 | Login | Cliente · servicio | `frontend/js/auth.js:21` | Normal | `r.access_token` empieza por `eyJ`; `r.expires_in` = 900; se guarda en memoria | `[COMPLETAR: solo "eyJ…" y 900]` |
| 6 | Crear | Cliente · vista | `frontend/js/app.js:82` | Normal | `sensor` = `{nombre, ubicacion, profundidad_cm: 15}` | `[COMPLETAR]` |
| 7 | Crear | Cliente · presentación | `frontend/js/sensores.js:39` | Normal | `estadoFormulario` = `cargando`; *Step Into* llega a `SensorRepositorio.crear` y a `HttpClient.request` | `[COMPLETAR]` |
| 8 | Crear | Backend · controlador | `agrodecide/http.py:92` | Normal | `tabla` = `sensores`, `identificador` = `None`, `usuario["rol"]` = `administrador` | `[COMPLETAR]` |
| 9 | Crear | Backend · caso de uso | `agrodecide/aplicacion.py:44` | **Condicional** `tabla == "sensores"` | Solo se detiene al crear sensores; `datos` trae los tres campos | `[COMPLETAR]` |
| 10 | Crear | Backend · dominio | `agrodecide/dominio.py:43` | Normal | `datos["profundidad_cm"]` = 15, dentro de [0.1, 1000] | `[COMPLETAR]` |
| 11 | Crear | Backend · repositorio | `agrodecide/repositorio.py:94` | Normal | Tras *Step Over*, `identificador` = `cursor.lastrowid` > 0 | `[COMPLETAR]` |
| 12 | 403 | Backend · caso de uso | `agrodecide/aplicacion.py:33` | **Condicional** `usuario["rol"] != rol` | Solo se detiene si el rol no alcanza: `usuario["rol"]` = `agricultor`, `rol` = `administrador` | `[COMPLETAR]` |
| 13 | 403 | Backend · controlador | `agrodecide/http.py:114` | Normal | `error.estado` = 403, `error.codigo` = `permiso_insuficiente`; no se llegó a `guardar` | `[COMPLETAR]` |
| 14 | 403 | Cliente · HTTP | `frontend/js/api.js:62` | **Condicional** `resp.status === 403` | `resp.status` = 403; se ejecuta `onSinPermiso` y la vista muestra el aviso | `[COMPLETAR]` |

## Flujo 1 — Inicio de sesión exitoso (breakpoints 1 a 5)

Como administrador. El token se recibe en `auth.js` (5), queda en
`HttpClient._token` (memoria, no `localStorage`) y el logpoint (2) confirma que
la petición siguiente ya lleva `Authorization: Bearer`.

## Flujo 2 — Crear un sensor (breakpoints 6 a 11)

El dato viaja: vista (6) → ViewModel (7) → repositorio y `HttpClient` →
controlador (8) → caso de uso (9) → agregado `Sensor` (10) → repositorio SQLite (11).

## Flujo 3 — Acceso rechazado, 403 (breakpoints 12 a 14)

Como agricultor, se intenta crear un sensor. La petición se rechaza en
`Identidad.autorizar` (12), **antes** de `Monitoreo.guardar`, porque
`http.py:88` autoriza antes de leer el cuerpo. El controlador la convierte en
`{"error": {"codigo", "mensaje"}}` (13) y el cliente la recibe en `api.js` (14),
que dispara el aviso de permiso insuficiente sin cerrar la sesión.

## Depuración de una prueba de integración

Configuración *Prueba de integración: CRUD de sensor y medición* de
`.vscode/launch.json`, que ejecuta en modo debug
`tests.test_api.PruebasAPI.test_crud_y_consistencia_sensor_medicion` con un
breakpoint en `agrodecide/aplicacion.py:44` (`Monitoreo.guardar`).

Observado: `[COMPLETAR: tabla, tipo de "recurso" tras Step Over y las primeras
entradas del Call Stack, que deben empezar en test_crud_y_consistencia_sensor_medicion
→ solicitar → ControladorHTTP.__call__ → despachar → guardar]`.

## Hallazgo

**Defecto.** Al pulsar **Ver** sobre un sensor que ya no existe (otra sesión lo
había eliminado) o con el servidor caído, la interfaz no mostraba nada.

**Cómo se encontró.** En el código anterior (`frontend/js/app.js`, commit
`a30db0d`), con un breakpoint en el `catch` del botón Ver (línea 143,
`if (e.status === 403) mostrarSinPermiso();`): `e.status` era
`[COMPLETAR: 404]` y `e.message` `[COMPLETAR]`. La condición solo atendía el 403,
así que cualquier otro error se descartaba sin estado de error. Además, el
detalle se mostraba con `alert()`, sin estados de cargando ni de error.

**Corrección.**
- `[HASH]` `feat(cliente): estados de detalle y de formulario en SensoresViewModel`:
  `verDetalle(id)` deja el resultado en `estadoDetalle`, y ningún error se descarta.
- `[HASH]` `fix(cliente): detalle en panel con cargando/vacío/error/éxito y estados del formulario de crear`:
  panel de detalle en lugar de `alert()`.

**Prueba que evita que vuelva.** `[HASH]`
`test(cliente): pruebas del detalle y del formulario; regresión del error descartado al ver un sensor`:
`ver el detalle de un sensor inexistente (404) deja el detalle en 'error' con mensaje`
y `ver el detalle sin conexión con el servidor deja el detalle en 'error'`
(`frontend/tests/detalle.test.js`).
