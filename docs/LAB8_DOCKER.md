# Laboratorio 8 — Infraestructura con Docker Compose

Levanta AgroDecide con Docker Compose: PostgreSQL, la API del backend y Adminer.

## Servicios

| Servicio | Imagen | Puerto host | Rol |
|---|---|---|---|
| `db` | postgres:17 | 5432 | Base de datos con volumen persistente y healthcheck |
| `api` | construida (`Dockerfile`) | 8001 | API agrícola v2 del backend (migra + siembra + sirve) |
| `adminer` | adminer | 8081 | Inspección visual de PostgreSQL |

## Puesta en marcha

```bash
# 1. Crear el .env a partir del ejemplo y ajustar valores
cp .env.example .env
#    editar .env: DB_PASSWORD y un JWT_SECRET de al menos 32 bytes

# 2. Construir y levantar
docker compose up -d --build

# 3. Revisar estado y logs
docker compose ps
docker compose logs api
docker compose logs db
```

Al arrancar, el contenedor `api` aplica las migraciones (`alembic upgrade head`),
siembra los 5 granjeros de desarrollo y queda sirviendo en
`http://localhost:8001`. El servicio `db` debe aparecer como **healthy** y `api`
en ejecución.

## Detalles de diseño

- **Escucha en 0.0.0.0:** el backend por defecto escucha en 127.0.0.1 (no
  accesible desde fuera del contenedor); `docker/serve.py` sirve la misma app en
  `0.0.0.0`. No se modificó el código del backend.
- **Usuario no root:** la imagen corre como el usuario `app` (uid 1001).
  Verificable con `docker compose exec api whoami`.
- **Un solo rol de BD:** para el laboratorio se usa un único usuario
  (`${DB_USER}`) que migra y opera. La separación productiva en dos roles
  (`agro` / `agro_migrator`) está documentada aparte en
  `database/security/setup_roles.sql` y no es objetivo de este lab.
- **Healthcheck de la API:** comprueba que el puerto 8001 acepta conexiones
  (chequeo TCP), sin depender de un endpoint `/salud` (que es tarea del
  integrante 2; si se agrega, puede cambiarse el healthcheck a `curl`).

## Prueba de persistencia (coordinación con integrante 4)

Con los servicios arriba, el integrante 4 ejecuta un flujo en Postman/cURL y
crea un registro; luego se verifica en Adminer y se comprueba que sobrevive a un
reinicio.

```bash
# a) Login como granjero sembrado (usa el DEV_PASSWORD del .env)
curl -s http://localhost:8001/api/v2/auth/login \
  -H "Content-Type: application/json" \
  -d '{"correo":"farmer01@agrodecide.co","contrasena":"AgroDecide-dev-2026"}'
# -> copia el "access_token" de la respuesta

# b) Ver fincas del usuario (toma un farm_id)
curl -s http://localhost:8001/api/v2/auth/me -H "Authorization: Bearer <TOKEN>"

# c) Crear un egreso en esa finca (registro que debe persistir)
curl -s http://localhost:8001/api/v2/farms/<FARM_ID>/transactions \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"category_id":1,"currency_id":1,"transaction_date":"2026-12-06","amount":25000,"description":"Prueba Docker"}'
```

### Verificar en Adminer
Abrir `http://localhost:8081`:
- Sistema: **PostgreSQL** · Servidor: **db** · Usuario: `${DB_USER}` ·
  Contraseña: `${DB_PASSWORD}` · Base de datos: `${DB_NAME}`.
- Buscar el registro en el esquema `fin`, tabla `financial_transactions`.
- **No incluir contraseñas en las capturas.**

### Persistencia vs. datos efímeros
```bash
docker compose down        # detiene y elimina contenedores, CONSERVA el volumen
docker compose up -d       # al volver, el registro SIGUE ahí
docker compose down -v     # ADEMÁS borra el volumen -> se pierden los datos
```
No ejecutar `down -v` hasta haber guardado las capturas de persistencia.

## Evidencias

- **E13:** `compose.yaml`, `.env.example` y la regla `.env` en `.gitignore`
  (ya presente). No mostrar el `.env` real.
- **E14:** salida de `docker compose ps` con `db` en **healthy** y `api` en
  ejecución.
- **E15–E16:** flujo de Postman/cURL anterior + Adminer + diferencia entre
  `down` y `down -v` (coordinado con integrante 4).
- **E17:** esta guía explica cómo levantar el proyecto.

## Archivos de este aporte

- `compose.yaml` — definición de los tres servicios (aporte del integrante 3).
- `.env.example` — variables de configuración (sin secretos reales).
- `Dockerfile`, `Dockerfile.simple`, `.dockerignore` — imagen del backend
  (corresponde al integrante 2; se incluyen para que el stack funcione ya y
  deben coordinarse con quien tenga esa parte).
- `docker/serve.py`, `docker/entrypoint.sh` — arranque en contenedor.
