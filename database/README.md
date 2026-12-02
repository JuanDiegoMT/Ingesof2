# Base de datos AgroDecide (PostgreSQL)

Capa de datos de producción de AgroDecide, derivada del diseño relacional del
dataset `IoT_Soil_Monitoring_Dataset_2025` (Montería, Córdoba). Organizada en
**13 dominios** como esquemas SQL separados y normalizada a 3NF.

Verificado en **PostgreSQL 16**: 90 tablas, 17 vistas, 118 llaves foráneas,
39 UNIQUE, 338 CHECK/NOT NULL, 175 índices. Las validaciones de integridad
(CHECK, UNIQUE, FK y los dos triggers) se ejecutan en
`database/tests/validate.sql` y todas pasan.

## Archivos

| Archivo | Contenido |
|---|---|
| `schema.sql` | DDL completo: esquemas, tablas, PK/FK/UNIQUE/CHECK |
| `indexes.sql` | Índices de rendimiento (FKs y búsquedas por tiempo/estado) |
| `constraints.sql` | Reglas transversales por trigger (asignaciones ≤ monto; stock ≥ 0) |
| `views.sql` | 17 vistas con cálculos derivados |
| `seeds/reference_data.sql` | Catálogos: roles, unidades, estados, capas de profundidad, cultivos |
| `tests/validate.sql` | Inserta datos y prueba que la BD rechaza violaciones |

## Crear la base desde cero

```bash
createdb agrodecide
psql -d agrodecide -f database/schema.sql
psql -d agrodecide -f database/indexes.sql
psql -d agrodecide -f database/constraints.sql
psql -d agrodecide -f database/views.sql
psql -d agrodecide -f database/seeds/reference_data.sql
```

## Validar (evidencia de que las restricciones funcionan)

```bash
psql -d agrodecide -f database/tests/validate.sql
# Debe imprimir T1..T7 = PASS
```

## Inspeccionar

```bash
psql -d agrodecide -c "\dn"                 # esquemas (dominios)
psql -d agrodecide -c "\dt iot.*"           # tablas del dominio IoT
psql -d agrodecide -c "SELECT * FROM fin.vw_crop_profitability;"
```
Con cliente gráfico (DBeaver, pgAdmin): conectar a la base `agrodecide` y
navegar por los esquemas `iam`, `farm`, `crop`, `monitor`, `env`, `iot`,
`calib`, `ops`, `fin`, `inv`, `ai`, `sync`, `dq`.

## Relación con el prototipo SQLite

El prototipo académico (`agrodecide/repositorio.py`) sigue usando **SQLite**
con su esquema mínimo (`usuarios`, `sensores`, `mediciones`) y **no se modifica**:
la API y las 19 pruebas actuales siguen funcionando igual.

Este diseño PostgreSQL es el **objetivo de producción** (AgroDecide 2.0). La
migración SQLite → PostgreSQL es necesaria porque el modelo completo usa
características que SQLite no ofrece de forma nativa: esquemas separados por
dominio, `TIMESTAMPTZ`, `NUMERIC` exacto para dinero, triggers con `plpgsql`,
`JSONB` e índices parciales. La ruta sugerida:

1. Levantar PostgreSQL y crear la base con los scripts de arriba.
2. Portar `RepositorioSQLite` a un repositorio PostgreSQL (psycopg) que hable
   con los nuevos esquemas, manteniendo la misma interfaz de puertos/adaptadores.
3. Migrar los datos existentes (sensores/mediciones) al nuevo modelo mediante el
   ETL (`etl/`) cuando se incorpore el dataset `IoT_Soil_Monitoring_Dataset_2025.xlsx`.

## Alcance implementado vs. documentado

Implementado y ejecutable: los 13 dominios con sus tablas, llaves, restricciones,
índices, vistas y catálogos. La **capa de embeddings vectoriales** (pgvector) y
el **ETL de carga del Excel** quedan definidos en estructura (`ai.knowledge_chunks`
referencia estable; tablas `dq.import_*`) pero su ejecución requiere,
respectivamente, la extensión `pgvector` y el archivo del dataset, que no se
incluyen en este entregable.


## Separación de roles de PostgreSQL

La configuración recomendada separa `agro_migrator` (propietario de esquemas y ejecutor de Alembic) de `agro` (credencial de runtime con permisos DML). Para instalarla en una base existente, sigue [la guía de separación de roles](../docs/POSTGRES_ROLE_SEPARATION.md) y ejecuta `database/security/setup_roles.sql` como administrador.
