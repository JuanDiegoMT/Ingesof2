# Depuración con breakpoints — AgroDecide P2

**Integrante 5** · rama `depuracion-docs`

Este documento recorre tres flujos del sistema con breakpoints repartidos entre
cliente (JavaScript, depurador de VS Code / Chrome DevTools) y backend (Python,
depurador de VS Code / `pdb`). Incluye al menos un breakpoint **condicional** y
un **logpoint**, la depuración de una prueba, y un **hallazgo** documentado con
su corrección, el commit y la prueba que lo evita en el futuro.

## Entorno de depuración

- **Backend:** Python 3.14. Depurador integrado de VS Code (extensión Python) o
  `python -m pdb`. Los breakpoints se ponen en `agrodecide/*.py`.
- **Cliente:** Node.js 26 para las pruebas (`node --test`) y Chrome DevTools
  para el código del navegador (`frontend/js/*.js`). Los breakpoints del cliente
  se ponen en los `.js` servidos a la página o en los archivos de prueba.
- **Cómo activar un breakpoint condicional / logpoint en VS Code:** clic
  derecho sobre el punto rojo del margen → *Edit Breakpoint* → *Expression*
  (condicional) o *Log Message* (logpoint).

## Tabla de puntos de validación (10 breakpoints)

| # | Flujo | Capa | Archivo:línea | Tipo | Expresión / mensaje | Qué se valida |
|---|---|---|---|---|---|---|
| 1 | Login | Cliente | `frontend/js/auth.js` → `iniciarSesion`, línea del `await this.http.post(...)` | Normal | — | El correo y la contraseña llegan al servicio antes de salir a la red. |
| 2 | Login | Cliente | `frontend/js/api.js` → `request`, línea `if (this._token) headers["Authorization"]...` | Logpoint | `Enviando {metodo} {ruta} token={!!this._token}` | Se confirma que la primera petición de login sale **sin** token. |
| 3 | Login | Backend | `agrodecide/http.py` → `despachar`, rama `"/auth/login"` | Normal | — | La ruta de login entra al caso de uso `iniciar_sesion`. |
| 4 | Login | Backend | `agrodecide/aplicacion.py` → `Identidad.iniciar_sesion`, línea del `if not self.contrasenas.verificar(...)` | Condicional | `usuario is None` | Se detiene **solo** cuando el correo no existe, para observar el uso del `hash_ficticio` (defensa de tiempo constante). |
| 5 | Login | Backend | `agrodecide/seguridad.py` → `Tokens.emitir` | Normal | — | Se inspecciona `exp = ahora + self.vigencia` (900 s) al emitir el token. |
| 6 | Crear recurso | Cliente | `frontend/js/sensores.js` → `SensoresViewModel.crear` | Normal | — | El objeto `sensor` tiene `nombre`, `ubicacion`, `profundidad_cm` antes de delegar al repositorio. |
| 7 | Crear recurso | Backend | `agrodecide/http.py` → `despachar`, línea `self.identidad.autorizar(usuario, "administrador")` | Normal | — | Antes de escribir, se exige rol administrador (POST/PUT/DELETE). |
| 8 | Crear recurso | Backend | `agrodecide/aplicacion.py` → `Monitoreo.guardar`, línea `recurso = self.modelos[tabla].desde_json(datos)` | Condicional | `tabla == "mediciones"` | Se observa la validación de dominio **solo** para mediciones (rango de humedad, formato RFC 3339). |
| 9 | Acceso rechazado | Backend | `agrodecide/aplicacion.py` → `Identidad.autorizar`, línea del `raise ErrorAPI(403, ...)` | Normal | — | Un agricultor que intenta POST recibe 403 `permiso_insuficiente`. |
| 10 | Acceso rechazado | Cliente | `frontend/js/api.js` → `request`, línea `if (resp.status === 403 && this.onSinPermiso)` | Normal | — | El 403 del backend dispara el callback `onSinPermiso` y lanza `ApiError`. |

## Flujo 1 — Login correcto e incorrecto

1. Breakpoint **#1** (`auth.js`): se verifica que `correo`/`contrasena` llegan al
   servicio y que la vista no llama directamente a `api.js`.
2. Logpoint **#2** (`api.js`): la consola muestra `token=false` en la petición de
   login, confirmando que el primer intento sale sin `Authorization`.
3. Breakpoint **#3** (`http.py`): la solicitud entra por la rama `/auth/login`.
4. Breakpoint condicional **#4** (`aplicacion.py`, `usuario is None`): con un
   correo inexistente el depurador se detiene y se observa que `hash_guardado`
   toma `self.hash_ficticio`. Con un correo válido **no** se detiene, lo que
   demuestra que la condición filtra bien.
5. Breakpoint **#5** (`seguridad.py`): al autenticar bien, se inspecciona el
   `exp` del token (900 s = 15 min).

## Flujo 2 — Crear recurso (POST /sensores como administrador)

1. Breakpoint **#6** (`sensores.js`): el viewmodel recibe el objeto a crear.
2. Breakpoint **#7** (`http.py`): se confirma el paso por `autorizar(usuario,
   "administrador")` antes de cualquier escritura.
3. Breakpoint condicional **#8** (`aplicacion.py`, `tabla == "mediciones"`): se
   usa para saltar sensores y detenerse solo al crear mediciones, inspeccionando
   la normalización de `instante` a UTC y la validación de `humedad_pct`.

## Flujo 3 — Acceso rechazado (agricultor hace POST /sensores)

1. Breakpoint **#9** (`aplicacion.py`): `usuario["rol"] == "agricultor"` y el
   código lanza `ErrorAPI(403, "permiso_insuficiente", ...)`.
2. Breakpoint **#10** (`api.js`): el cliente recibe `status === 403`, ejecuta
   `onSinPermiso(err.mensaje)` y relanza `ApiError`, dejando la pantalla en
   estado de error sin cerrar la sesión.

## Depuración de una prueba

Se depuró `tests/doubles/test_casos_uso.py::PruebasMonitoreo.test_guardar_datosInvalidos_noTocaElRepositorio`
poniendo un breakpoint en `agrodecide/aplicacion.py` → `Monitoreo.guardar`, en la
línea `recurso = self.modelos[tabla].desde_json(datos)`.

Comando con depurador de terminal:

```bash
py -m pdb -m unittest tests.doubles.test_casos_uso.PruebasMonitoreo.test_guardar_datosInvalidos_noTocaElRepositorio
```

Observación: con `profundidad_cm = -1`, `desde_json` lanza `ErrorAPI(400,
"entrada_invalida")` **antes** de llegar a `self.repositorio.guardar(...)`. Al
continuar, `repositorio.guardar.assert_not_called()` pasa. Esto confirma, paso a
paso, la regla "no se guarda nada si una validación falla".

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

**Corrección.**
- `HASH_02` `feat(cliente): estados de detalle y de formulario en SensoresViewModel`:
  `verDetalle(id)` guarda el resultado en `estadoDetalle` y ningún error se descarta.
- `HASH_04` `fix(cliente): detalle en panel con cargando/vacío/error/éxito y estados del formulario de crear`:
  panel de detalle en lugar de `alert()`.

Tras la corrección, el mismo escenario muestra *"El sensor no existe o ya fue
eliminado (404)."* en el panel de detalle.

![Hallazgo corregido: el panel muestra el error 404](evidencias/depuracion/hallazgo-despues.png)

**Prueba que evita que vuelva.** `HASH_03`
`test(cliente): pruebas del detalle y del formulario; regresión del error descartado al ver un sensor`:
`ver el detalle de un sensor inexistente (404) deja el detalle en 'error' con mensaje`
y `ver el detalle sin conexión con el servidor deja el detalle en 'error'`
(`frontend/tests/detalle.test.js`).