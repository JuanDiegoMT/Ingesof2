# Resultados de ejecución (línea base)

Evidencia de ejecución al día de hoy. Las cifras provienen de correr la suite
existente, no de documentación.

## Backend (Python unittest)

```
Ran 19 tests ... OK
```

- 10 pruebas unitarias de dominio (`tests/unit/test_dominio.py`)
- 3 pruebas de casos de uso con dobles (`tests/doubles/test_casos_uso.py`)
- 6 pruebas de integración de API (`tests/test_api.py`)

## Cobertura (coverage.py)

| Módulo | Cobertura |
|---|---|
| `agrodecide/aplicacion.py` | 98% |
| `agrodecide/dominio.py` | 97% |
| `agrodecide/http.py` | 87% |
| `agrodecide/repositorio.py` | 96% |
| `agrodecide/seguridad.py` | 80% |

Dominio **97%** y aplicación **98%** superan el mínimo académico del 70%.
Reporte HTML en `docs/cobertura/html/`.

## Frontend (node --test)

```
# tests 6
# pass 6
# fail 0
```

## Base de datos PostgreSQL

Validada en PostgreSQL 16 con `database/tests/validate.sql`: las 7
comprobaciones (CHECK de humedad y pH, UNIQUE, FK y los dos triggers de reglas
de negocio) dan **PASS**. Reproducible con:

```bash
createdb agrodecide
psql -d agrodecide -f database/migrations/0001_baseline.sql
psql -d agrodecide -f database/tests/validate.sql
```

## Resumen por escenario

| Escenario | Estado |
|---|---|
| TEST-11 (esquema/migración PostgreSQL) | PASS |
| TEST-01 a TEST-10, TEST-13 a TEST-15 | Por ejecutar (aplican al prototipo) |
| TEST-05, TEST-13, TEST-14, TEST-20 | Parcial |
| TEST-16 (E2E frontend) | Por implementar |
| TEST-12 (integración API↔PostgreSQL) | NO IMPLEMENTADO |
| TEST-17 (LLM), TEST-18 (RAG), TEST-19 (PWA/offline) | NO IMPLEMENTADO |

## Pendientes para cerrar el plan de pruebas

- Formalizar TEST-01..TEST-10 como casos del plan (muchos ya cubiertos por la
  suite actual) y ampliar seguridad (TEST-13) y dobles (TEST-14).
- `scripts/run-all-tests.ps1` (comando único) y `docs/testing/TRACEABILITY.md`
  (3 historias de usuario).
- Hacer que `validate.sql` devuelva código de salida ≠ 0 ante un FAIL.
- Lo demás (TEST-12, 16, 17, 18, 19) es alcance de AgroDecide 2.0.
