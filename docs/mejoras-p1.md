# Mejoras desde el Prototipo 1 — AgroDecide P2

**Integrante 5** · rama `depuracion-docs`

Tabla de mejoras aplicadas tras la entrega del P1 (commit `8abc567`, 2026-11-17),
cada una con su evidencia en el historial de Git. Los commits y PRs son reales y
verificables con `git log --oneline --all`.

| # | Observación / pendiente del P1 | Cambio aplicado en P2 | Evidencia (commit / PR) |
|---|---|---|---|
| 1 | El arranque fallaba en Windows porque exigía `libargon2` del sistema (`RuntimeError`). | Respaldo automático con `argon2-cffi` cuando falta `libargon2`; hashes `$argon2id$...` compatibles entre entornos. | `69dd5fd feat(seguridad): respaldo Argon2id con argon2-cffi cuando falta libargon2` |
| 2 | La construcción de la app instanciaba el hash directamente, sin selección de implementación. | `crear_app()` usa `crear_hash_argon2()`, que elige la implementación disponible en tiempo de ejecución. | `9d1eace refactor(arranque): usar crear_hash_argon2() al construir la app` |
| 3 | Faltaba documentar la compatibilidad Argon2id multiplataforma. | Nota de compatibilidad en el README explicando el respaldo y cómo instalarlo. | `af2504e docs(readme): nota de compatibilidad Argon2id sin libargon2` |
| 4 | El P1 no entregaba cliente web funcional. | Cliente web con login JWT, CRUD de sensores, estados de UI y pruebas del cliente. | `f7521f8 feat(cliente): cliente web con login JWT, CRUD de sensores y pruebas del cliente` · PR #1 |
| 5 | Cobertura de backend sin pruebas unitarias de dominio ni dobles. | 10 pruebas unitarias del dominio (estilo AAA) y 3 con dobles de casos de uso. | `9f18d9b tests backend, pruebas unitarias del dominio y dobles en casos de uso` · PR #2 |
| 6 | Sin documentación de depuración ni reporte de cobertura versionado. | `docs/breakpoints.md`, reporte de cobertura en `docs/cobertura/` y trazabilidad. | rama `depuracion-docs` (este PR) |
| 7 | README orientado solo al P1, sin un comando único de pruebas ni de cobertura. | README actualizado: ejecución de backend y cliente, variables con ejemplos, un comando de pruebas y otro de cobertura. | rama `depuracion-docs` (este PR) |

## Estado de `openapi.yaml`

El contrato de la API **no cambió** entre el P1 y el P2: las rutas
(`/api/v1/auth/*`, `/api/v1/sensores`, `/api/v1/mediciones`, `/api/v1/mi-perfil`,
`/openapi.yaml`), los códigos de estado (201/200/400/401/403/404/405/409) y los
esquemas de `Sensor` y `Medicion` siguen idénticos. La prueba
`test_publicacion_openapi` (`tests/test_api.py`) verifica que la API publica el
mismo `openapi.yaml` del repositorio byte a byte.

> Si durante el P2 el equipo modifica cualquier endpoint o esquema, actualizar
> `openapi.yaml` en el mismo commit del cambio y añadir una fila a esta tabla.
