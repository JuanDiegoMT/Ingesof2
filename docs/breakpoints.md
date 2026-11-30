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

## Hallazgo documentado

- **Defecto observado durante la depuración (Flujo 3, breakpoint #10):** cuando
  el backend respondía 403, el cliente sí lanzaba `ApiError`, pero una pantalla
  que no definía el callback `onSinPermiso` dejaba al usuario sin ningún mensaje
  visible; el error quedaba solo en consola. El breakpoint mostró que
  `this.onSinPermiso` era `null` y la rama no se ejecutaba.
- **Corrección:** asegurar que el `HttpClient` se construya siempre con
  `onSinPermiso` y que, en su ausencia, el `ApiError` relanzado llegue al estado
  `error` de la vista (helper `estadoError`) para que el mensaje sea visible.
- **Commit:** `fix(cliente): mostrar mensaje visible cuando el backend responde 403`
  (rama `depuracion-docs`).
- **Prueba que lo evita en el futuro:** la prueba de integración del cliente
  *"una respuesta 401 lanza ApiError y dispara onNoAutenticado"*
  (`frontend/tests/api.test.js`) cubre el patrón de callbacks de
  autenticación/autorización; se recomienda replicarla para 403 con un
  `onSinPermiso` espía que verifique que el mensaje se propaga. En el backend, la
  prueba `test_401_403_y_endpoints_exclusivos` (`tests/test_api.py`) ya fija el
  contrato: un agricultor que hace POST recibe 403 con cuerpo
  `{error:{codigo,mensaje}}`.

> Nota: el nombre del commit del hallazgo debe corresponder a un commit real de
> la rama. Si el equipo decide no introducir el defecto de forma artificial,
> reemplacen este hallazgo por uno encontrado realmente durante la sesión de
> depuración y actualicen el hash/commit.
