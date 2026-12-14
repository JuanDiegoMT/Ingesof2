# Mejoras desde el Prototipo 1 — AgroDecide P2

Tabla de mejoras aplicadas tras la entrega del P1 (commit `8abc567`, 2026-11-17),
cada una con su evidencia en el historial de Git. Los commits y PRs son reales y
verificables con `git log --oneline --all`.

| # | Observación / pendiente del P1 | Cambio aplicado en P2 | Evidencia (commit / PR) |
|---|---|---|---|
| 1 | El arranque fallaba en Windows porque exigía `libargon2` del sistema (`RuntimeError`). | Respaldo automático con `argon2-cffi` cuando falta `libargon2`; hashes `$argon2id$...` compatibles entre entornos. | `69dd5fd feat(seguridad): respaldo Argon2id con argon2-cffi cuando falta libargon2` |
| 2 | La construcción de la app instanciaba el hash directamente, sin selección de implementación. | `crear_app()` usa `crear_hash_argon2()`, que elige la implementación disponible en tiempo de ejecución. | `9d1eace refactor(arranque): usar crear_hash_argon2() al construir la app` |
| 3 | Faltaba documentar la compatibilidad Argon2id multiplataforma. | Nota de compatibilidad en el README explicando el respaldo y cómo instalarlo. | `af2504e docs(readme): nota de compatibilidad Argon2id sin libargon2` |
| 4 | El P1 no entregaba cliente web funcional. | Cliente web con login JWT, CRUD de sensores, estados de UI y pruebas del cliente. | `f7521f8 feat(cliente): cliente web con login JWT, CRUD de sensores y pruebas del cliente` |
| 5 | Cobertura de backend sin pruebas unitarias de dominio ni dobles. | 10 pruebas unitarias del dominio (estilo AAA) y 3 con dobles de casos de uso. | `9f18d9b tests backend, pruebas unitarias del dominio y dobles en casos de uso` |
| 6 | Sin documentación de depuración ni reporte de cobertura versionado. | `docs/breakpoints.md` y reporte de cobertura en `docs/cobertura/`. | PR #3 · `3ec2872`, `ca512f6` |
| 7 | README orientado solo al P1, sin un comando único de pruebas ni de cobertura. | README actualizado: ejecución de backend y cliente, variables con ejemplos, un comando de pruebas y otro de cobertura. | PR #3 · `860dcd1` |
| 8 | Pendiente del P2: el detalle de un sensor se mostraba con `alert()` y descartaba los errores distintos de 403 (hallazgo de depuración). | Estado de detalle en el ViewModel, panel con cargando/vacío/error/éxito y estados del formulario de crear. | PR [N.º] · `0af3e24`, `a18355f`, prueba `c26465c` |
| 9 | Pendiente del P2: faltaban pruebas del cliente para el 403 y para el login con credenciales incorrectas. | Pruebas de `onSinPermiso` y de `AuthService` ante un 401. | PR [N.º] · `5dd5388` |
| 10 | La suite del backend fallaba sin `psycopg` y, con `psycopg` pero sin servidor, se quedaba esperando la conexión (en Windows, minutos). | Las pruebas de `tests/integracion/` comprueban la conexión una sola vez con límite de 2 s y se saltan si no hay `psycopg` o servidor. | PR [N.º] · `72b445e` |
| 11 | El comando `node --test frontend/tests/` del README falla en Node 22 (el directorio no se acepta como patrón). | Comando con patrón entre comillas, requisitos de pruebas y enlace a la trazabilidad. | PR [N.º] · `636a153` |
| 12 | La trazabilidad usaba identificadores provisionales y `docs/trazabilidad.md` no existía. | Matriz con HU-02, HU-04 y HU-06 del P1 y sus criterios Given–When–Then originales. | PR [N.º] · `5711be7` |
| 13 | Los breakpoints del P2 estaban planeados pero sin valores observados ni capturas. | Sesión real de 14 breakpoints en los tres flujos, con valores observados, capturas y el hallazgo documentado. | PR [N.º] · `812bf66`, `67a3be5` |
| 14 | El análisis de cobertura no explicaba la diferencia de `seguridad.py` entre entornos (70 % frente a 80 %). | Cifras actualizadas y análisis de la ruta `argon2-cffi` (Windows) frente a `libargon2` (Linux). | PR [N.º] · `e83a4e2` |

## Estado de `openapi.yaml`

El contrato de la API **no cambió** entre el P1 y el P2: las rutas
(`/api/v1/auth/*`, `/api/v1/sensores`, `/api/v1/mediciones`, `/api/v1/mi-perfil`,
`/openapi.yaml`), los códigos de estado (201/200/400/401/403/404/405/409) y los
esquemas de `Sensor` y `Medicion` siguen idénticos. La prueba
`test_publicacion_openapi` (`tests/test_api.py`) verifica que la API publica el
mismo `openapi.yaml` del repositorio byte a byte.

> Si durante el P2 el equipo modifica cualquier endpoint o esquema, actualizar
> `openapi.yaml` en el mismo commit del cambio y añadir una fila a esta tabla.