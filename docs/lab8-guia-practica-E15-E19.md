# Laboratorio 8 — Guía práctica de evidencias E15, E16, E19 (Integrante 4)

Pasos para ejecutar en tu máquina. Cada bloque dice qué capturar.
Datos tomados del código real del proyecto (API v2, puerto 8001).

---

## PASO 0 — Levantar el proyecto con Docker

```powershell
git pull origin main
Copy-Item .env.example .env
```

Edita `.env` y completa, como mínimo:
- `JWT_SECRET` → una cadena de **32 caracteres o más** (si no, la API no arranca).
- `DB_PASSWORD` → cualquier contraseña local.
- `DEV_PASSWORD` → déjalo como está (`AgroDecide-dev-2026`): es la contraseña de los
  granjeros de prueba que se siembran solos.

Levanta todo:

```powershell
docker compose up -d --build
docker compose ps
```

Espera a que el servicio `db` aparezca como **healthy**.

Comprueba el endpoint de salud (sin login):

```powershell
curl -i http://localhost:8001/api/v1/salud
```

Debe responder `200` y `{"estado": "saludable", "servicio": "AgroDecide API"}`.

---

## PASO 1 — E15: Postman + Adminer

### 1.1 Login

- **Método:** POST
- **URL:** `http://localhost:8001/api/v2/auth/login`
- **Headers:** `Content-Type: application/json`
- **Body (raw / JSON):**

```json
{
  "correo": "farmer01@agrodecide.co",
  "contrasena": "AgroDecide-dev-2026"
}
```

La respuesta trae un `access_token`. Cópialo.

### 1.2 Crear un recurso (producto de inventario)

- **Método:** POST
- **URL:** `http://localhost:8001/api/v2/inventory/products`
- **Headers:**
  - `Content-Type: application/json`
  - `Authorization: Bearer <pega-aquí-el-access_token>`
- **Body (raw / JSON):**

```json
{
  "product_name": "Abono organico de prueba"
}
```

La respuesta debe ser `201` con un `product_id`.

### 1.3 Ver el registro en Adminer

- Abre `http://localhost:8081`
- **Motor:** PostgreSQL
- **Servidor:** `db`
- **Usuario / Contraseña:** los de tu `.env` (`DB_USER` / `DB_PASSWORD`)
- **Base de datos:** `agrodecide`
- Abre el esquema `inv`, tabla **`products`**, y muestra la fila
  "Abono organico de prueba" recién creada.

> **Captura E15:** Postman (login + creación con el 201) y Adminer mostrando la
> fila en `inv.products`. **Oculta el token** (tápalo) en la captura.

---

## PASO 2 — E16: `down` vs `down -v`

Con el producto del paso anterior visible en Adminer.

### 2.1 `down` conserva los datos

```powershell
docker compose down
docker compose up -d
```

Vuelve a Adminer (`inv.products`): **el producto sigue ahí**.

> **Captura (parte 1):** Adminer con el producto todavía presente.

### 2.2 `down -v` borra los datos

```powershell
docker compose down -v
docker compose up -d
```

Vuelve a Adminer: la tabla `inv.products` ya **no tiene** ese producto (la base se
reinició vacía y solo quedan los datos de las migraciones/seed).

> **Captura (parte 2):** Adminer sin el producto.

> **Texto E16:** "`docker compose down` elimina los contenedores y la red, pero
> conserva los volúmenes nombrados, por eso los datos persisten. `docker compose
> down -v` elimina también el volumen `datos-db`, por lo que la base de datos
> arranca vacía y los datos se pierden."

---

## PASO 3 — E18: disparar el workflow (el archivo ya está subido)

```powershell
git pull origin main
git tag v0.8.0
git push origin v0.8.0
```

GitHub → pestaña **Actions** → workflow **"Imagen"** → espera el check **verde**.

> **Captura E18:** el archivo `imagen.yml` y la ejecución en verde en Actions.

---

## PASO 4 — E19: paquete público + ejecución desde GHCR

### 4.1 Hacer público el paquete

GitHub → **Packages** del repo → abre el paquete `ingesof2` →
**Package settings** → **Change visibility** → **Public**.
Confirma que tiene las etiquetas `v0.8.0` y `latest`.

### 4.2 Descargar y ejecutar la imagen publicada

```powershell
docker rmi ghcr.io/juandiegomt/ingesof2:v0.8.0
docker pull ghcr.io/juandiegomt/ingesof2:v0.8.0
docker run -d -p 8001:8001 `
  -e AGRODECIDE_JWT_SECRET=secreto_de_al_menos_32_caracteres_1234 `
  --name api-remota ghcr.io/juandiegomt/ingesof2:v0.8.0
```

> **Nota:** esta imagen sola no tiene PostgreSQL, así que las migraciones del
> arranque fallarán; eso es normal. Para E19 basta con demostrar que la imagen se
> **descargó de GHCR** y que el **endpoint de salud responde 200** (el salud no
> usa la base de datos). Espera unos segundos y consulta:

```powershell
curl -i http://localhost:8001/api/v1/salud
```

Debe dar `200` con `{"estado": "saludable", ...}`.

> **Captura E19:** la página del paquete en GitHub con `v0.8.0` y `latest`, más la
> salida de `docker pull` / `docker run` y la respuesta `200` del endpoint de
> salud.

---

## PASO 5 — E20: ya está listo

Copia las respuestas de `docs/lab8-e20-analisis.md` al PDF.

---

## Limpieza al terminar (opcional)

```powershell
docker rm -f api-remota
docker compose down
```
