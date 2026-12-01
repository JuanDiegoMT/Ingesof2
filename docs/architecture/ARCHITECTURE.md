# Arquitectura de AgroDecide

## Visión general

AgroDecide es una aplicación web local de apoyo a decisiones agrícolas. El
repositorio contiene **dos implementaciones de persistencia** en distinta etapa
de madurez:

1. **Prototipo académico (operativo):** backend Python con WSGI y **SQLite**.
2. **AgroDecide 2.0 (en construcción):** esquema relacional **PostgreSQL** en
   `database/`, aún sin adaptador ni endpoints que lo usen en tiempo de
   ejecución.

Se mantiene el **monolito modular**. No se introducen microservicios sin una
razón concreta.

## Backend (prototipo) — arquitectura hexagonal

Separación por capas (puertos y adaptadores):

```
HTTP/WSGI (http.py, __main__.py)
        │
Casos de uso (aplicacion.py)
        │
Dominio (dominio.py)  ──  Seguridad (seguridad.py)
        │
Repositorio SQLite (repositorio.py)
```

- **Dominio** (`dominio.py`): entidades `Sensor` y `Medicion`, validadores de
  texto y número, y `ErrorAPI` para errores consistentes.
- **Aplicación** (`aplicacion.py`): orquesta los casos de uso sobre el dominio
  y el repositorio.
- **Seguridad** (`seguridad.py`): hash **Argon2id** (biblioteca del sistema
  `libargon2`, con respaldo `argon2-cffi` compatible) y **tokens de acceso
  firmados (JWT HS256)**.
- **Repositorio** (`repositorio.py`): SQLite con tablas `usuarios`
  (correo, hash, rol), `sensores` (nombre, ubicación, profundidad_cm) y
  `mediciones` (sensor_id, instante, humedad_pct), con integridad referencial
  (`ON DELETE RESTRICT`).
- **HTTP** (`http.py`): enruta los endpoints documentados en `openapi.yaml`.

### API (OpenAPI 3.0.3)

`/auth/registro`, `/auth/login`, `/mi-perfil`, `/sensores`, `/sensores/{id}`,
`/mediciones`, `/mediciones/{id}` (GET/POST/PUT/DELETE según corresponde).

## Frontend (prototipo)

Cliente web en `frontend/` con HTML, CSS y JavaScript plano que consume la API
(login, CRUD de sensores y mediciones). **No** hay todavía la PWA React/TS/Vite
que contempla la 2.0.

## Capa de datos 2.0 (PostgreSQL)

`database/` contiene el esquema relacional de producción: 13 dominios como
esquemas SQL separados, 90 tablas normalizadas a 3NF, llaves foráneas, UNIQUE,
CHECK, índices, 17 vistas y 2 triggers de reglas de negocio. Validado en
PostgreSQL 16 (`database/tests/validate.sql`, T1..T7 = PASS). Documentación en
`docs/db/`.

**Pendiente de integración:** adaptador PostgreSQL (SQLAlchemy/psycopg),
servicios de aplicación y endpoints que usen este esquema; seed de 5 granjeros;
migraciones con Alembic.

## Objetivo 2.0

Migrar la persistencia autoritativa de SQLite a PostgreSQL, conservando la
arquitectura hexagonal (misma interfaz de repositorio, nuevo adaptador), y
construir sobre ella los módulos de negocio (fincas, cultivos, finanzas,
inventario, sensores), frontend PWA, y —en fases posteriores— LLM local, RAG,
MCP, ML y sincronización offline. Las decisiones de arquitectura se registran
en `docs/architecture/decisions/`.
