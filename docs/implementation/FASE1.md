# Fase 1 — Fundaciones de PostgreSQL

Primer paso real de AgroDecide 2.0: conexión a PostgreSQL, migraciones con
Alembic y seed de los 5 granjeros de desarrollo, con prueba de integración
sobre PostgreSQL real.

## Qué se implementó

- **Conexión** (`backend/db.py`): cadena de conexión psycopg desde el entorno
  (`AGRODECIDE_PG_DSN` o variables `PG*`), sin credenciales en el código.
- **Migraciones** (`alembic/`, `alembic.ini`): la revisión baseline
  `0001_baseline` aplica el esquema desde los `.sql` de `database/` (única
  fuente de verdad). `alembic upgrade head` inicializa una base vacía
  automáticamente; los cambios siguientes van como nuevas revisiones.
- **Seed** (`database/seeds/seed_dev_farmers.py`): crea 5 granjeros
  (`farmer01..05`), cada uno dueño de **una** finca, con 2 parcelas, ciclo(s)
  de cultivo (papa/yuca/aguacate; `farmer01` con varios), un gasto, inventario
  y mediciones de sensor simuladas. **Idempotente** (correrlo varias veces no
  duplica). Contraseñas con **Argon2id** y sal independiente por usuario; la
  contraseña de desarrollo viene de `AGRODECIDE_DEV_PASSWORD` (no de producción).
- **Prueba** (`tests/database/test_seed_farmers.py`): verifica 5 granjeros,
  usuarios y correos únicos, una finca por granjero, idempotencia y hashes
  Argon2id válidos (texto plano rechazado, contraseña correcta verifica, misma
  contraseña → hashes distintos).
- **Un comando** (`scripts/db-setup.ps1` / `.sh`): crea base, migra, siembra y
  prueba.

## Cómo correrlo

```powershell
pip install -r requirements-2.0.txt
# copiar .env.example a .env y ajustar AGRODECIDE_DB_URL / AGRODECIDE_PG_DSN
./scripts/db-setup.ps1        # Windows PowerShell
```
```bash
bash scripts/db-setup.sh      # Linux/Mac
```

## Evidencia (ejecutado en PostgreSQL 16)

- `alembic upgrade head` sobre base vacía → **90 tablas**, versión
  `0001_baseline`.
- Seed → `farmer01..farmer05` creados.
- Prueba de integración → **5 pruebas OK**.
- Verificación SQL independiente tras correr el seed 3 veces (idempotencia):
  5 usuarios, 5 fincas, 10 parcelas, 6 ciclos, 10 observaciones — sin
  duplicados.

## Pendiente (siguiente slice)

- Adaptador de repositorio PostgreSQL que exponga la misma interfaz que
  `agrodecide/repositorio.py`, y migrar los casos de uso.
- Endpoints REST que usen PostgreSQL (hoy el API del prototipo sigue en SQLite).
- `alembic downgrade` probado y limitaciones de rollback documentadas.
