# Adaptador de la API a PostgreSQL

Conecta la API del prototipo a PostgreSQL **sin cambiar el dominio ni los casos
de uso**: el mismo "puerto" (interfaz de repositorio), otro "adaptador"
(arquitectura hexagonal). El prototipo SQLite sigue funcionando; se elige el
motor por variable de entorno.

## Qué se implementó

- **Adaptador** (`backend/repositorio_pg.py`): `RepositorioPostgres` con la
  misma interfaz que `RepositorioSQLite` (crear_usuario, usuario_por_correo/_id,
  obtener, listar, guardar, eliminar), con los mismos errores de negocio
  (404/409). Consultas parametrizadas; mapea las violaciones de PostgreSQL
  (UNIQUE, FK) a los mismos `ErrorAPI` que el prototipo.
- **Migración** (`alembic/versions/0002_prototipo_compat.py`): crea el esquema
  `prototipo` con `usuarios/sensores/mediciones` (mismas restricciones que
  SQLite). El DDL vive solo aquí (no lo crea el adaptador).
- **Selección de motor** (`agrodecide/__main__.py`): `AGRODECIDE_DB_BACKEND`
  = `postgres` usa el adaptador; cualquier otro valor (por defecto) mantiene
  SQLite. No rompe lo existente.
- **Pruebas** (`tests/integracion/`): las de integración se movieron aquí para
  no chocar con el paquete `database/` de la raíz. Se **saltan** si no hay
  PostgreSQL configurado (no fallan).

## Pruebas

- `test_api_postgres.py` — la API completa sobre PostgreSQL: registro, login,
  JWT, autorización por rol y CRUD de sensores y mediciones, verificando la
  persistencia directamente contra PostgreSQL. Cubre los códigos **201, 200,
  400, 401, 403, 404, 409 y 204**.
- `test_seed_farmers.py` — el seed de los 5 granjeros (de la Fase 1).

## Evidencia (ejecutado en PostgreSQL 16)

- `alembic upgrade head` → migraciones `0001_baseline` y `0002_prototipo_compat`.
- `tests/integracion` con PostgreSQL → **13 pruebas OK** (8 de API + 5 de seed).
- Suite completa `discover -s tests`:
  - **con** PostgreSQL → 32 pruebas OK.
  - **sin** PostgreSQL → 27 OK con las de integración saltadas (la suite del
    prototipo sigue intacta).

## Cómo correrlo

```bash
pip install -r requirements-2.0.txt
# PostgreSQL corriendo y variables en .env (AGRODECIDE_DB_URL / AGRODECIDE_PG_DSN)
bash scripts/db-setup.sh      # Linux/Mac  (o ./scripts/db-setup.ps1 en Windows)
# Para servir la API sobre PostgreSQL:
AGRODECIDE_DB_BACKEND=postgres python -m agrodecide servir
```

## Pendiente (siguiente slice)

- Exponer los endpoints de la **2.0** (fincas, cultivos, finanzas…) sobre los
  servicios de aplicación y el esquema agrícola, no solo las tablas del
  prototipo. El esquema `prototipo` es el puente de transición.
