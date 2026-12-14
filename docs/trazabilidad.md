# Trazabilidad: de los requisitos a las pruebas — AgroDecide P2

Tres historias de usuario del MVP, tomadas del informe del Prototipo 1
([docs/ENTREGA_PROTOTIPO_1.md](ENTREGA_PROTOTIPO_1.md), sección 1(d)), con cada
uno de sus criterios Given–When–Then tal como quedaron escritos allí, la prueba
automática que lo verifica y su resultado.

Comandos (desde la raíz del repositorio):

```bash
python -m unittest discover -s tests -v      # backend (en Windows: py)
node --test "frontend/tests/*.test.js"       # cliente
```

## HU-02 · Inicio de sesión

> Como usuario, quiero iniciar sesión, para acceder a las tareas autorizadas de mi rol.

| Criterio de aceptación | Prueba que lo verifica | Resultado |
|---|---|---|
| Dadas credenciales vigentes, cuando inicio sesión, entonces recibo 200 y un token con 900 segundos de vigencia. | `test_registro_login_hash_y_duplicados` (`tests/test_api.py`): el login responde 200 con `token_type = Bearer` y `expires_in = 900`. `test_vencimiento_jwt` (`tests/test_api.py`): el mismo token es rechazado con 401 a los 900 s. | Pasa |
| | `el token se adjunta en Authorization: Bearer` (`frontend/tests/api.test.js`): el cliente envía el token recibido en las peticiones siguientes. | Pasa |
| Dada una contraseña incorrecta, cuando inicio sesión, entonces recibo 401 y el formulario conserva únicamente el correo. | `test_registro_login_hash_y_duplicados` (`tests/test_api.py`): login con contraseña incorrecta → 401. `test_iniciarSesion_contrasenaIncorrecta_401SinEmitirToken` (`tests/doubles/test_casos_uso.py`): no se emite token. | Pasa |
| | `un login con credenciales incorrectas (401) deja AuthService en 'error' sin token` (`frontend/tests/auth.test.js`). La limpieza del campo contraseña (`frontend/js/app.js`) se comprueba en el video; no tiene prueba automática porque el proyecto no incluye pruebas de interfaz de punta a punta. | Pasa |

## HU-04 · Catálogo de sensores

> Como agricultor, quiero identificar el sensor, la ubicación y la profundidad, para seleccionar una serie pertinente.

| Criterio de aceptación | Prueba que lo verifica | Resultado |
|---|---|---|
| Dado un sensor registrado, cuando consulto el catálogo, entonces recibo 200 y puedo identificarlo por nombre, ubicación y profundidad en cm. | `test_crud_y_consistencia_sensor_medicion` (`tests/test_api.py`): el agricultor lista (200) y recibe exactamente el sensor creado con `nombre`, `ubicacion` y `profundidad_cm`. | Pasa |
| | `una respuesta 200 se mapea correctamente a datos` (`frontend/tests/api.test.js`) y `una lista con datos produce el estado 'exito'` (`frontend/tests/auth.test.js`). | Pasa |
| Dado un identificador inexistente, cuando consulto su detalle con sesión válida, entonces recibo 404. | `test_crud_y_consistencia_sensor_medicion` (`tests/test_api.py`): tras eliminar el sensor, `GET /sensores/{id}` responde 404. | Pasa |
| | `ver el detalle de un sensor inexistente (404) deja el detalle en 'error' con mensaje` (`frontend/tests/detalle.test.js`): el cliente muestra el error en lugar de descartarlo. | Pasa |

## HU-06 · Gestión de sensores

> Como administrador, quiero crear, consultar, editar y eliminar sensores, para mantener el inventario de puntos de medición.

| Criterio de aceptación | Prueba que lo verifica | Resultado |
|---|---|---|
| Dado un JWT de administrador, cuando creo un sensor válido y sin mediciones, luego consulto, edito y elimino el registro, entonces obtengo en orden 201, 200, 200 y 204. | `test_crud_y_consistencia_sensor_medicion` (`tests/test_api.py`): `POST` 201 con `Location`, `GET` 200, `PUT` 200 y, una vez retirada su medición, `DELETE` 204. | Pasa |
| | `test_guardar_datosValidos_delegaUnaVezConElRecursoDeDominio` (`tests/doubles/test_casos_uso.py`): el caso de uso guarda una sola vez el recurso validado. | Pasa |
| Dado un JWT de agricultor, cuando intento crear un sensor válido, entonces recibo 403. | `test_401_403_y_endpoints_exclusivos` (`tests/test_api.py`): `POST /sensores` como agricultor → 403 y el listado no cambia. | Pasa |
| | `una respuesta 403 lanza ApiError y dispara onSinPermiso con el mensaje del backend` (`frontend/tests/api.test.js`). | Pasa |

### Criterio complementario (agregado por el equipo en el P2)

| Criterio de aceptación | Prueba que lo verifica | Resultado |
|---|---|---|
| Dado un administrador, cuando intenta crear un sensor con profundidad negativa, entonces recibe 400 y no se guarda nada. | `test_validacion_y_cors` (`tests/test_api.py`), `test_desdeJson_profundidadBajoElMinimo_lanza400` (`tests/unit/test_dominio.py`), `test_guardar_datosInvalidos_noTocaElRepositorio` (`tests/doubles/test_casos_uso.py`) y `crear con error del backend deja el formulario en 'error' y no recarga la lista` (`frontend/tests/detalle.test.js`). | Pasa |

La interfaz actual no ofrece edición de sensores; la operación `PUT` del
criterio de HU-06 se verifica en la API y queda pendiente en el cliente.
