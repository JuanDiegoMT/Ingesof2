# Separación de roles PostgreSQL

AgroDecide usa dos credenciales distintas para PostgreSQL:

| Rol | Uso | Permisos |
|---|---|---|
| `agro_migrator` | Alembic y cambios de esquema | Propietario de los esquemas/objetos de AgroDecide; puede ejecutar DDL |
| `agro` | API, seeds y operaciones normales | `USAGE` de esquemas y DML de aplicación; no crea ni altera objetos |

La API nunca debe conectarse como `agro_migrator`. Alembic exige
`AGRODECIDE_MIGRATION_DB_URL` y falla de forma explícita si no está definida;
no reutiliza las variables `PGUSER`/`PGPASSWORD` del backend.

## Aplicación única en una base existente

Antes de empezar, confirma que estás en la base correcta y que tienes un
respaldo reciente. El script transfiere la propiedad de los esquemas y objetos
de AgroDecide al nuevo rol, pero no borra ni reconstruye tablas o datos.

Desde PowerShell, en la raíz del repositorio:

```powershell
psql -U postgres -h localhost -p 5432 -d agrodecide -f database/security/setup_roles.sql
```

El script crea `agro_migrator` como `NOLOGIN`, transfiere a ese rol los
esquemas/objetos de AgroDecide y `public.alembic_version`, concede a `agro`
permisos de runtime y configura privilegios por defecto para futuros objetos
creados por Alembic.

Habilita el login y establece una contraseña interactiva. Conéctate como
administrador:

```powershell
psql -U postgres -h localhost -p 5432 -d agrodecide
```

Dentro de `psql`:

```sql
ALTER ROLE agro_migrator LOGIN;
\password agro_migrator
\q
```

No guardes la contraseña en el repositorio ni en archivos versionados.

## Variables PowerShell

Solicita la contraseña del migrador sin escribirla en el historial:

```powershell
$secureMigration = Read-Host "Password for agro_migrator" -AsSecureString
$migrationPassword = [System.Net.NetworkCredential]::new("", $secureMigration).Password
$migrationEncoded = [uri]::EscapeDataString($migrationPassword)
$env:AGRODECIDE_MIGRATION_DB_URL = "postgresql+psycopg://agro_migrator:$migrationEncoded@localhost:5432/agrodecide"
$env:AGRODECIDE_TEST_CLEANUP_DSN = $env:AGRODECIDE_MIGRATION_DB_URL
```

Configura por separado la contraseña del usuario de aplicación:

```powershell
$secureApp = Read-Host "Password for agro" -AsSecureString
$appPassword = [System.Net.NetworkCredential]::new("", $secureApp).Password
$appEncoded = [uri]::EscapeDataString($appPassword)
$env:AGRODECIDE_PG_DSN = "postgresql://agro:$appEncoded@localhost:5432/agrodecide"
```

Estas variables solo permanecen en la sesión actual de PowerShell. Repite
la configuración al abrir una terminal nueva. La URL de migración debe
utilizarse únicamente para Alembic y la limpieza de fixtures de integración.

## Aplicar y verificar migraciones

```powershell
python -m alembic current
python -m alembic upgrade head
python -m alembic current
```

La revisión actual de esta rama es `0004_runtime_privileges`.

Verifica permisos con `psql`:

```sql
SELECT current_user;
SELECT has_schema_privilege('agro', 'fin', 'CREATE') AS app_can_create_schema;
SELECT has_table_privilege('agro', 'fin.sale_payments', 'SELECT') AS app_can_read_payments;
SELECT has_table_privilege('agro', 'fin.sale_payments', 'INSERT') AS app_can_record_payments;
SELECT has_table_privilege('agro', 'fin.sale_payments', 'DELETE') AS app_can_delete_payments;
SELECT has_schema_privilege('agro_migrator', 'fin', 'CREATE') AS migrator_can_create;
```

Resultados esperados:

- `app_can_create_schema = false`
- `app_can_read_payments = true`
- `app_can_record_payments = true`
- `app_can_delete_payments = false`
- `migrator_can_create = true`

La cuenta de aplicación puede consultar y registrar pagos, pero no borrar
registros del libro financiero. No hay endpoint HTTP para modificar o eliminar
pagos. Las pruebas de integración limpian sus fixtures usando
`AGRODECIDE_TEST_CLEANUP_DSN`, separado de la conexión de la API.

## Ejecución normal

- Para cambiar el esquema: define `AGRODECIDE_MIGRATION_DB_URL` y ejecuta
  `python -m alembic upgrade head`.
- Para iniciar la API, ejecutar seeds o ejecutar operaciones normales:
  define `AGRODECIDE_PG_DSN` con el usuario `agro`.
- Para las pruebas que crean pagos y limpian sus datos: define también
  `AGRODECIDE_TEST_CLEANUP_DSN` con la conexión de `agro_migrator`.

No configures `AGRODECIDE_MIGRATION_DB_URL` en el entorno del servicio web
ni en producción para el proceso de la API.
