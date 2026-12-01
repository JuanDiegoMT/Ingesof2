# Matriz de pruebas

Los 20 escenarios del plan de validación técnica, mapeados al estado real del
repositorio. Estados: **PASS** (ejecutado y válido), **Por ejecutar** (aplica
hoy, falta correrlo/implementar el caso), **Parcial**, **NO IMPLEMENTADO** (la
funcionalidad no existe aún).

| ID | Valida | Estado | Nota |
|---|---|---|---|
| TEST-01 | Disponibilidad API y contrato OpenAPI | Por ejecutar | API prototipo + `openapi.yaml` existen |
| TEST-02 | Registro y persistencia de cuenta | Por ejecutar | `/auth/registro` implementado |
| TEST-03 | Autenticación y hashing Argon2id | Por ejecutar | `/auth/login`; Argon2id en `seguridad.py` |
| TEST-04 | Validez de JWT y sesión | Por ejecutar | Token firmado HS256 |
| TEST-05 | Control de acceso por rol | Parcial | Hay `rol` y `/mi-perfil`; modelo admin mínimo |
| TEST-06 | Creación y validación de sensor | Por ejecutar | Límites profundidad 0.1–1000 en dominio |
| TEST-07 | Consulta/paginación de sensores | Por ejecutar | `limite`/`desplazamiento` en API |
| TEST-08 | Update/delete de sensor | Por ejecutar | Incluye 409 por integridad referencial |
| TEST-09 | CRUD de mediciones | Por ejecutar | Humedad 0–100%, duplicados 409 |
| TEST-10 | Persistencia e integridad transaccional | Por ejecutar | SQLite; FK activas |
| TEST-11 | Esquema y migración PostgreSQL | **PASS** | `validate.sql` T1..T7 PASS en PG16 |
| TEST-12 | Lógica de negocio + integración PostgreSQL | NO IMPLEMENTADO | Backend usa SQLite; faltan adaptador/servicios/endpoints |
| TEST-13 | Validación de entrada y seguridad básica | Parcial | Consultas parametrizadas; faltan pruebas de seguridad |
| TEST-14 | Servicios de negocio con mocks/fakes | Parcial | `tests/doubles/` (3); ampliar |
| TEST-15 | Auth e integración HTTP del frontend | Por ejecutar | `frontend/tests/` existen |
| TEST-16 | CRUD end-to-end del frontend | Por implementar | Requiere Playwright; cliente existe |
| TEST-17 | LLM local (WebLLM/Qwen) | NO IMPLEMENTADO | No existe en el repo |
| TEST-18 | RAG, grounding y seguridad del LLM | NO IMPLEMENTADO | Tablas `ai.*` definidas; sin pipeline |
| TEST-19 | PWA, offline y sincronización | NO IMPLEMENTADO | Tablas `sync.*` definidas; sin cliente |
| TEST-20 | Regresión completa y cumplimiento académico | Parcial | Ver checklist abajo |

## Cumplimiento académico (Prototipo 2)

| Requisito | Mínimo | Actual | Estado |
|---|---|---|---|
| Pruebas unitarias de dominio | ≥ 10 | 10 (`test_dominio.py`) | OK (ajustado) |
| Pruebas de casos de uso con dobles | ≥ 3 | 3 (`test_casos_uso.py`) | OK |
| Pruebas de integración de API (201,200,400,401,403,404) | ≥ 6 | 6 (`test_api.py`) | OK (verificar que cubran los 6 códigos) |
| Pruebas unitarias de frontend | ≥ 2 | 6 (`auth/api.test.js`) | OK |
| Pruebas HTTP de frontend | ≥ 2 | incluidas en `api.test.js` | Verificar |
| Cobertura de dominio | ≥ 70% | ~87% total | Verificar por capa |
| Cobertura de aplicación | ≥ 70% | ~87% total | Verificar por capa |
| Trazabilidad de 3 historias de usuario | 3 | — | Pendiente (`TRACEABILITY.md`) |
| Comando único para toda la suite | 1 | — | Pendiente (`scripts/run-all-tests.ps1`) |
| Reportes HTML de cobertura | sí | `docs/cobertura/html/` | OK |
| Ejecución reproducible desde clon limpio | sí | sí | OK |
| Plan de depuración (10 breakpoints, 1 condicional, 1 logpoint) | sí | `docs/breakpoints.md` | Parcial (verificar) |

## Interpretación honesta

Hoy el repositorio cumple el núcleo académico del Prototipo 2 (prototipo
funcional, pruebas, cobertura, base de datos validada). Lo que el plan marcaría
como **NO IMPLEMENTADO** (integración PostgreSQL, LLM, RAG, PWA/offline) es
alcance de **AgroDecide 2.0**, no del prototipo. Correr el plan hoy da el
diagnóstico de línea base para arrancar la 2.0.
