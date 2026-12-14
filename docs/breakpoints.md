# Validación de flujos con breakpoints — AgroDecide P2

**Responsable:** Jorge Andrés Hernández García (Integrante 5)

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
- **Antes de empezar en Chrome:** pestaña *Network* con *Disable cache* activado,
  recarga con Ctrl+Shift+R y, en el panel *Breakpoints*, clic derecho →
  *Remove all breakpoints*. Chrome guarda los breakpoints de sesiones anteriores y
  los reubica en otras líneas cuando el archivo cambia.
- En cada parada se leen los valores en *Watch* (las expresiones de la tabla) y en
  *Variables* / *Scope*, se revisa el *Call Stack* y se avanza con *Step Over* (F10)
  o se entra con *Step Into* (F11). En Python, `usuario` es una fila de SQLite
  (`sqlite3.Row`): sus campos se leen en *Watch* con `usuario["rol"]`, no
  desplegándolo en *Variables*.

## Tabla de puntos de validación

Líneas del código de la rama `fix/estados-cliente-y-depuracion` a partir del commit
`a18355f` (cliente con el panel de detalle). La etiqueta `v0.2.0` anterior apunta a
un código más viejo, donde estas líneas no coinciden.

| # | Flujo | Capa | Ubicación | Tipo | Expresiones en *Watch* → valor esperado | Valor observado |
|---|---|---|---|---|---|---|
| 1 | Login | Cliente · vista | `frontend/js/app.js:32` | Normal | `$("correo").value` → correo del administrador | `$("correo").value` = `"admin@example.invalid"`; Call Stack: `(anonymous)` en app.js:32 |
| 2 | Login | Cliente · HTTP | `frontend/js/api.js:37` | **Logpoint** ``` `${metodo} ${ruta} token=${!!this._token}` ``` | Consola: `POST /api/v1/auth/login token=false` y luego `GET /api/v1/sensores… token=true` | Consola: `POST /api/v1/auth/login token=false` y luego `GET /api/v1/sensores?limite=50 token=true` |
| 3 | Login | Backend · controlador | `agrodecide/http.py:70` | Normal | `metodo` → `"POST"`; `ruta` → `"/api/v1/auth/login"` | `metodo` = `'POST'`, `ruta` = `'/api/v1/auth/login'`; Call Stack: `despachar` (http.py:70) ← `__call__` (http.py:112) |
| 4 | Login | Backend · caso de uso | `agrodecide/aplicacion.py:22` | Normal | `usuario["rol"]` → `"administrador"`; `usuario["id"]` → entero > 0 | `usuario["rol"]` = `'administrador'`, `usuario["id"]` = `1`; Call Stack: `iniciar_sesion` (aplicacion.py:22) ← `despachar` (http.py:70) ← `__call__` (http.py:112) |
| 5 | Login | Cliente · servicio | `frontend/js/auth.js:21` | Normal | `r.access_token.slice(0, 3)` → `"eyJ"`; `r.expires_in` → `900` | `r.access_token.slice(0, 3)` = `"eyJ"`, `r.expires_in` = `900` |
| 6 | Crear | Cliente · vista | `frontend/js/app.js:82` | Normal | `sensor` → `{nombre, ubicacion, profundidad_cm: 15}` | `sensor` = `{nombre: "Sonda debug", ubicacion: "Parcela 1", profundidad_cm: 15}`; la vista muestra "Guardando…" |
| 7 | Crear | Cliente · presentación | `frontend/js/sensores.js:39` | Normal | `this.estadoFormulario` → `"cargando"`; con *Step Into* (F11) se entra a `SensorRepositorio.crear` y luego a `HttpClient.request` | La vista muestra "Guardando…" (`estadoFormulario` en `"cargando"`) |
| 8 | Crear | Backend · controlador | `agrodecide/http.py:92` | Normal | `tabla` → `"sensores"`; `identificador` → `None`; `usuario["rol"]` → `"administrador"` | `tabla` = `'sensores'`, `identificador` = `None`, `usuario["rol"]` = `'administrador'`; Call Stack: `despachar` (http.py:92) ← `__call__` (http.py:112) |
| 9 | Crear | Backend · caso de uso | `agrodecide/aplicacion.py:44` | **Condicional** `tabla == "sensores"` | `datos` → diccionario con `nombre`, `ubicacion` y `profundidad_cm` | `tabla` = `'sensores'`, `datos` = `{'nombre': 'Sonda debug', 'ubicacion': 'Parcela 1', 'profundidad_cm': 15}`; Call Stack: `guardar` (aplicacion.py:44) ← `despachar` (http.py:92) |
| 10 | Crear | Backend · dominio | `agrodecide/dominio.py:43` | Normal | `datos["profundidad_cm"]` → `15` (rango permitido: 0.1 a 1000) | `datos["profundidad_cm"]` = `15`; Call Stack: `desde_json` (dominio.py:43) ← `guardar` (aplicacion.py:44) ← `despachar` (http.py:92) |
| 11 | Crear | Backend · repositorio | `agrodecide/repositorio.py:94` | Normal | Al detenerse `identificador` → `None`; tras *Step Over* (F10) → el id nuevo (entero > 0) | Al detenerse `identificador` = `None`; tras *Step Over* `identificador` = `3` (el sensor nuevo, id 3) |
| 12 | 403 | Backend · caso de uso | `agrodecide/aplicacion.py:33` | **Condicional** `usuario["rol"] != rol` | `usuario["rol"]` → `"agricultor"`; `rol` → `"administrador"`. Con el administrador no se detiene | `usuario["rol"]` = `'agricultor'` (`usuario["id"]` = `2`), `rol` = `'administrador'`; Call Stack: `autorizar` (aplicacion.py:33) ← `despachar` (http.py:88) |
| 13 | 403 | Backend · controlador | `agrodecide/http.py:114` | Normal | `error.estado` → `403`; `error.codigo` → `"permiso_insuficiente"`; en *Call Stack* no aparece `guardar` | `error.estado` = `403`, `error.codigo` = `'permiso_insuficiente'`; Call Stack: `__call__` (http.py:114) ← `main`, sin `guardar` |
| 14 | 403 | Cliente · HTTP | `frontend/js/api.js:62` | **Condicional** `resp.status === 403` | `resp.status` → `403`; `err.mensaje` → `"El rol no tiene permiso para esta operación."` | `resp.status` = `403`, `err.mensaje` = `"El rol no tiene permiso para esta operación."` |

### Evidencias

Capturas en [`docs/evidencias/depuracion/`](evidencias/depuracion/). Las
contraseñas, el hash y los tokens aparecen tapados con la marca `[oculto]`.

| # | Captura |
|---|---|
| 1 | ![BP1 app.js:32](evidencias/depuracion/bp01-login-app-js-32.png) |
| 2 | ![BP2 logpoint api.js:37](evidencias/depuracion/bp02-logpoint-api-js-37.png) |
| 3 | ![BP3 http.py:70](evidencias/depuracion/bp03-login-http-py-70.png) |
| 4 | ![BP4 aplicacion.py:22](evidencias/depuracion/bp04-login-aplicacion-py-22.png) |
| 5 | ![BP5 auth.js:21](evidencias/depuracion/bp05-login-auth-js-21.png) |
| 6 | ![BP6 app.js:82](evidencias/depuracion/bp06-crear-app-js-82.png) |
| 7 | ![BP7 sensores.js:39](evidencias/depuracion/bp07-crear-sensores-js-39.png) |
| 8 | ![BP8 http.py:92](evidencias/depuracion/bp08-crear-http-py-92.png) |
| 9 | ![BP9 aplicacion.py:44](evidencias/depuracion/bp09-crear-aplicacion-py-44.png) |
| 10 | ![BP10 dominio.py:43](evidencias/depuracion/bp10-crear-dominio-py-43.png) |
| 11 | ![BP11 repositorio.py:94](evidencias/depuracion/bp11-crear-repositorio-py-94.png) ![BP11 tras Step Over](evidencias/depuracion/bp11-crear-repositorio-step-over.png) |
| 12 | ![BP12 aplicacion.py:33](evidencias/depuracion/bp12-403-aplicacion-py-33.png) |
| 13 | ![BP13 http.py:114](evidencias/depuracion/bp13-403-http-py-114.png) |
| 14 | ![BP14 api.js:62](evidencias/depuracion/bp14-403-api-js-62.png) |

## Flujo 1 — Inicio de sesión exitoso (breakpoints 1 a 5)

Como administrador. El token se recibe en `auth.js` (5), queda en
`HttpClient._token` (memoria, no `localStorage`) y el logpoint (2) confirma que
la petición siguiente ya lleva `Authorization: Bearer`.

## Flujo 2 — Crear un sensor (breakpoints 6 a 11)

El dato viaja: vista (6) → ViewModel (7) → repositorio y `HttpClient` →
controlador (8) → caso de uso (9) → agregado `Sensor` (10) → repositorio SQLite (11).

## Grabación adicional — petición del cliente detenida en el handler

Para mostrar que el breakpoint se activa por una petición real del navegador (y
no al ejecutar un script aparte):

1. En VS Code, abre `agrodecide/http.py` y pon un breakpoint en la línea
   `recurso = self.monitoreo.guardar(tabla, datos, identificador)`, dentro de
   `ControladorHTTP.despachar`.
2. Inicia **Backend: servir en modo debug** desde *Run and Debug*. Esta
   configuración de `.vscode/launch.json` lee el `.env` local. Comprueba que
   `AGRODECIDE_CORS_ORIGINS` incluya `http://127.0.0.1:8080` y que la cuenta
   administradora exista en la base configurada.
3. En otra terminal, desde la raíz del repositorio, ejecuta
   `py -m http.server 8080 --directory frontend`. Abre
   `http://127.0.0.1:8080/index.html` e inicia sesión en el cliente.
4. Crea un sensor desde el formulario. La ejecución debe detenerse en
   `despachar`; el *Call Stack* incluirá `despachar` y `__call__`, y en
   *Variables* aparecerán `tabla = "sensores"`, `datos` con el cuerpo JSON y
   `env["PATH_INFO"] = "/api/v1/sensores"`. En *Watch* puedes inspeccionar
   `env["HTTP_AUTHORIZATION"]` para confirmar el encabezado Bearer.
5. Graba esa parada, avanza con F10 y muestra que la creación termina. No
   incluyas la contraseña ni el JWT completo en el video: si lo muestras,
   enmascara su valor y conserva visible el prefijo `Bearer`.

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

Observado: `tabla` = `'sensores'`; tras *Step Over*, `type(recurso).__name__` = `'Sensor'`.
Call Stack: `guardar` (aplicacion.py:44) ← `despachar` (http.py:92) ← `__call__` (http.py:112)
← `solicitar` (test_api.py:57) ← `test_crud_y_consistencia_sensor_medicion` (test_api.py).

![Prueba de integración detenida en aplicacion.py:44](evidencias/depuracion/prueba-integracion-aplicacion-py-44.png)

## Hallazgo

**Defecto.** Al pulsar **Ver** sobre un sensor que ya no existe (otra sesión lo
había eliminado) o con el servidor caído, la interfaz no mostraba nada: ni el
detalle ni un mensaje de error.

**Cómo se encontró.** Sesión de depuración en Chrome DevTools sobre el código
anterior (`frontend/js/app.js`, commit `a30db0d`):

1. Como administrador se creó el sensor "Sonda debug" y, desde otra ventana, se eliminó.
2. En la primera ventana, sin recargar, se pulsó **Ver**.
3. Breakpoint en la línea 143, dentro del `catch` del botón Ver
   (`if (e.status === 403) mostrarSinPermiso();`), con las expresiones
   `e.status` y `e.message` en *Watch*.

| Expresión | Valor esperado | Valor observado |
|---|---|---|
| `e.status` | 403 o un error manejado | `404` |
| `e.message` | Mensaje visible para el usuario | `"El recurso solicitado no existe."` |
| Pantalla tras *Step Over* (F10) | Mensaje de error | Sin cambios: el depurador salta a la línea 145 y no se muestra nada |

La condición del `catch` solo atendía el 403, así que cualquier otro error (404,
falta de conexión) se descartaba en silencio. Además, el detalle se mostraba con
`alert()`, sin estados de cargando ni de error.

![Hallazgo: depurador detenido en app.js:143 con e.status = 404](evidencias/depuracion/hallazgo-antes.png)

![Hallazgo: tras Step Over el depurador salta a la línea 145 y la pantalla no cambia](evidencias/depuracion/hallazgo-antes-step-over.png)

**Corrección.**
- `0af3e24` `feat(cliente): estados de detalle y de formulario en SensoresViewModel`:
  `verDetalle(id)` guarda el resultado en `estadoDetalle` y ningún error se descarta.
- `a18355f` `fix(cliente): detalle en panel con cargando/vacío/error/éxito y estados del formulario de crear`:
  panel de detalle en lugar de `alert()`.

Tras la corrección, el mismo escenario muestra *"El sensor no existe o ya fue
eliminado (404)."* en el panel de detalle.

![Hallazgo corregido: el panel muestra el error 404](evidencias/depuracion/hallazgo-despues.png)

**Prueba que evita que vuelva.** `c26465c`
`test(cliente): pruebas del detalle y del formulario; regresión del error descartado al ver un sensor`:
`ver el detalle de un sensor inexistente (404) deja el detalle en 'error' con mensaje`
y `ver el detalle sin conexión con el servidor deja el detalle en 'error'`
(`frontend/tests/detalle.test.js`).