# AgroDecide — Entrega final

[![Integración continua](https://github.com/JuanDiegoMT/Ingesof2/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/JuanDiegoMT/Ingesof2/actions/workflows/ci.yml)

**Ingeniería de Software II (2016702) · Ingeniería de Sistemas y Computación · Universidad Nacional de Colombia, sede Bogotá**

AgroDecide es una aplicación web de apoyo a la gestión agrícola que permite a los agricultores consultar información de sus fincas, parcelas, cultivos y sensores, registrar mediciones de campo y conocer el contexto de sus actividades productivas. Su objetivo es facilitar la interpretación de los datos agrícolas y apoyar la toma de decisiones desde una interfaz accesible.

La aplicación utiliza la **API agrícola v2**, PostgreSQL y un cliente web adaptable a diferentes tamaños de pantalla. La infraestructura del backend se ejecuta con Docker Compose y cuenta con pruebas automatizadas e integración continua mediante GitHub Actions.

[Repositorio del proyecto](https://github.com/JuanDiegoMT/Ingesof2) · [GitHub Actions](https://github.com/JuanDiegoMT/Ingesof2/actions/workflows/ci.yml)

## 1. Integrantes

- Juan Diego Mendoza Torres
- Sergio Tovar Vásquez
- Oscar Daniel Aguas Quiroz
- Nicolás Arturo Jaramillo Garrido
- Jorge Andrés Hernández García

## 2. Funcionalidades y alcance

| Módulo | Funcionalidad |
| --- | --- |
| Identidad | Inicio de sesión, consulta de perfil, token JWT, autorización por roles (agricultor y consultor) y acceso a las fincas asociadas a la cuenta. |
| Fincas | Consulta de fincas, parcelas, ciclos de cultivo y resumen financiero. |
| Monitoreo | Consulta de dispositivos, sensores, ubicación, profundidad, últimas lecturas e historial de observaciones. La interfaz incluye gestión de dispositivos y mediciones manuales. |
| Mercado | Consulta de precios históricos disponibles en los datos del proyecto; no se presentan como cotizaciones en tiempo real. |
| Gestión agrícola | La API incluye operaciones de ciclos de cultivo, cosechas, actividades, tareas, inventario, clientes, ventas, pagos y rentabilidad. Su disponibilidad en la API no implica que todos los flujos estén implementados en el cliente web. |
| Asistente agrícola | Rutas de recuperación de evidencia (RAG) y registro de preguntas; la recuperación depende de los modelos, dependencias e índices disponibles. No es necesaria para iniciar el backend ni para el flujo central. |

Las cuentas de demostración y las mediciones iniciales son sintéticas. No representan información obtenida de sensores físicos instalados en campo. Los gráficos ilustrativos se distinguen de los registros almacenados en PostgreSQL.

### Flujo principal del MVP

El flujo principal del MVP se centra en el acceso a la información agrícola de la API v2 y comprende tres historias de usuario:

1. **HU-02 — Inicio de sesión:** el agricultor accede a la aplicación con su cuenta.
2. **HU-12 — Consulta y selección de fincas:** consulta las fincas asociadas a su cuenta, selecciona una de ellas y accede a su información y parcelas.
3. **HU-04 — Catálogo de sensores:** consulta los dispositivos y sensores asociados a la finca seleccionada.

Recorrido: **Inicio de sesión → Mis fincas → Sensores**.

### Capturas del flujo principal

**HU-02 — Inicio de sesión como agricultor**

![Inicio de sesión como agricultor](docs/evidencias/flujo-final/01-inicio-sesion.png)

**HU-12 — Consulta y selección de fincas**

![Consulta de fincas propias](docs/evidencias/flujo-final/02-consulta-fincas.png)

**HU-04 — Catálogo de sensores**

![Catálogo de sensores de la finca seleccionada](docs/evidencias/flujo-final/03-catalogo-sensores.png)

## 3. Tecnologías

| Componente | Tecnología |
| --- | --- |
| Backend | Python 3.12 en la imagen Docker; servidor WSGI y API REST agrícola v2. |
| Persistencia | PostgreSQL 17, psycopg 3, SQL y migraciones con Alembic/SQLAlchemy. |
| Autenticación | JWT HS256, hash de contraseñas Argon2id y autorización basada en roles. |
| Cliente web | HTML, CSS y JavaScript sin framework; peticiones HTTP mediante `fetch`. |
| Contenedores | Docker, Docker Compose y Adminer para inspección local de la base de datos. |
| Pruebas | `unittest`, `node:test` y Coverage.py. |
| Integración continua | GitHub Actions. |

El repositorio conserva módulos de la API anterior y pruebas de compatibilidad con SQLite. El entorno recomendado para ejecutar la aplicación actual es PostgreSQL; no es necesario iniciar el servidor antiguo en el puerto 8000.

## 4. Arquitectura y contenedores

```mermaid
flowchart LR
    U[Usuario] --> W[Cliente web HTML CSS JS<br/>localhost:8080]
    subgraph D[Docker Compose]
        A[Backend API v2<br/>Python 3.12 / WSGI<br/>8001]
        B[(PostgreSQL 17<br/>5432)]
        V[(Volumen datos-db)]
        M[Adminer<br/>8081 en el host]
        A -->|psycopg / SQL| B
        B --- V
        M -->|Conexión interna db:5432| B
    end
    W -->|HTTP / JSON / JWT| A
```

El cliente web se sirve fuera de Docker y no se conecta directamente a PostgreSQL. El backend gestiona la autenticación, las validaciones, el acceso a los recursos y la persistencia.

| Servicio | Dirección en el host | Responsabilidad |
| --- | --- | --- |
| Cliente web | http://localhost:8080 | Interfaz de usuario servida desde `frontend/`. |
| `api` | http://localhost:8001 | API agrícola v2. |
| `db` | `localhost:5432` | Base de datos PostgreSQL; en la red interna de Compose se usa `db:5432`. |
| `adminer` | http://localhost:8081 | Administración de PostgreSQL para desarrollo. |

### Decisiones de infraestructura

- `Dockerfile`: construcción multietapa sobre `python:3.12-slim`; separa la instalación de dependencias del entorno de ejecución y utiliza el usuario `app` (UID 1001), sin privilegios root.
- `.dockerignore`: excluye, entre otros, los archivos locales de configuración sensible, dependencias locales, pruebas, documentación y el cliente web del contexto enviado al build.
- `compose.yaml`: define los servicios `api`, `db` y `adminer`, el volumen `datos-db` y las comprobaciones de salud. La API espera que PostgreSQL esté saludable mediante `depends_on` con `condition: service_healthy`.
- `docker/entrypoint.sh`: aplica las migraciones de Alembic, ejecuta el seed de las cuentas de demostración y arranca el servidor.
- `docker/serve.py`: permite que el servidor escuche en `0.0.0.0:8001` dentro del contenedor.

Se utiliza Docker Compose en lugar de exigir instalaciones individuales de Python y PostgreSQL para el backend, reduciendo diferencias de configuración entre equipos. El volumen conserva los datos independientemente del ciclo de vida de los contenedores.

## 5. Ejecución del proyecto

### Requisitos previos

- Git.
- Docker Engine con Docker Compose v2 (en Windows, Docker Desktop iniciado).
- Python 3 para servir el cliente web. Para ejecutar pruebas locales se recomienda Python 3.12 y Node.js 22, como en CI.
- Puertos 8001, 5432, 8080 y 8081 disponibles.

### 5.1. Arranque desde un clon limpio

Desde una terminal Bash:

```bash
git clone https://github.com/JuanDiegoMT/Ingesof2.git
cd Ingesof2
cp .env.example .env
docker compose up --build
```

Desde Windows PowerShell:

```powershell
git clone https://github.com/JuanDiegoMT/Ingesof2.git
cd Ingesof2
Copy-Item .env.example .env
docker compose up --build
```

La plantilla contiene valores de ejemplo suficientes para iniciar el entorno local. No se necesita crear manualmente el esquema ni las cuentas de demostración. Para dejar los contenedores en segundo plano, se puede utilizar `docker compose up -d --build` en su lugar.

> Para un entorno distinto del desarrollo local, sustituir las credenciales y el secreto JWT de ejemplo antes del primer arranque. No usar estos valores para producción. Si se modifica la contraseña del seed después de que los usuarios ya existan, el seed no cambia automáticamente sus contraseñas.

### 5.2. Verificar el backend

En otra terminal, situada en la raíz del repositorio:

```bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose exec api id
```

Los servicios `db` y `api` deben estar en estado `healthy`; `adminer` debe estar en ejecución. La comprobación de usuario debe mostrar `uid=1001(app)`.

Consultar el endpoint de salud:

```powershell
Invoke-RestMethod http://localhost:8001/api/v1/salud
```

O abrir [http://localhost:8001/api/v1/salud](http://localhost:8001/api/v1/salud). Respuesta esperada, HTTP 200:

```json
{"estado":"saludable","servicio":"AgroDecide API"}
```

En una base vacía, Alembic aplica el esquema inicial y las migraciones posteriores. El seed crea cinco agricultores y un consultor de ejemplo, junto con las fincas, parcelas, dispositivos, sensores y registros sintéticos. El consultor queda asignado a la finca de `farmer01`. En reinicios, el seed reutiliza la información existente y completa los datos de demostración sin duplicarlos. Las contraseñas no se imprimen en los logs de inicialización.

### 5.3. Ejecutar el cliente web

Mantener Docker en ejecución. Desde otra terminal, en la raíz del repositorio:

```bash
python -m http.server 8080 --directory frontend
```

Abrir [http://localhost:8080](http://localhost:8080). En `frontend/js/config.js`, la URL del backend se construye con el nombre de host del navegador y el puerto 8001; también puede configurarse mediante `window.AGRO_BACKEND_URL` antes de cargar los scripts.

El entorno de Compose autoriza los orígenes `http://localhost:8080` y `http://127.0.0.1:8080` mediante CORS.

### 5.4. Cuentas de demostración

| Cuenta | Rol de demostración |
| --- | --- |
| `farmer01@agrodecide.co` | Agricultor |
| `farmer02@agrodecide.co` | Agricultor |
| `farmer03@agrodecide.co` | Agricultor |
| `farmer04@agrodecide.co` | Agricultor |
| `farmer05@agrodecide.co` | Agricultor |
| `consultor01@agrodecide.co` | Consultor |

La contraseña inicial corresponde al valor `DEV_PASSWORD` del `.env` utilizado al crear la base. Cada agricultor tiene una finca propia; el consultor tiene acceso de lectura a la finca de `farmer01`. Así se pueden comparar los permisos sobre los mismos recursos.

### 5.5. Detener o reiniciar servicios

```bash
docker compose stop    # Detener sin eliminar contenedores
docker compose start   # Iniciar nuevamente
docker compose down    # Eliminar contenedores y red, conservando el volumen
```

**Advertencia:** `docker compose down -v` elimina también el volumen y sus datos. No utilizarlo sobre una base con información que se quiera conservar.

Para inspeccionar la base de desarrollo mediante Adminer, abrir [http://localhost:8081](http://localhost:8081), seleccionar PostgreSQL, indicar servidor `db` y utilizar los valores locales de `DB_NAME`, `DB_USER` y `DB_PASSWORD`.

## 6. Variables de entorno y seguridad

El archivo `.env.example` es la plantilla versionada. El archivo `.env` real está excluido mediante `.gitignore` y no debe añadirse a los commits ni aparecer en las capturas.

### Configuración de Docker Compose

| Variable de `.env` | Propósito |
| --- | --- |
| `DB_NAME` | Nombre de la base de datos de desarrollo. |
| `DB_USER` | Usuario de PostgreSQL empleado por Compose. |
| `DB_PASSWORD` | Contraseña de la base de datos. |
| `JWT_SECRET` | Clave de firma JWT; como mínimo 32 bytes. |
| `DEV_PASSWORD` | Contraseña inicial de las cuentas del seed de demostración. |

### Variables internas del backend y de pruebas

| Variable | Propósito |
| --- | --- |
| `AGRODECIDE_PG_DSN` | Conexión a PostgreSQL para la API y el seed. |
| `AGRODECIDE_MIGRATION_DB_URL` | URL SQLAlchemy para ejecutar migraciones. |
| `AGRODECIDE_TEST_CLEANUP_DSN` | Conexión de limpieza controlada de fixtures de integración. |
| `AGRODECIDE_JWT_SECRET` | Secreto JWT utilizado por el backend. |
| `AGRODECIDE_DEV_PASSWORD` | Contraseña para crear las cuentas sintéticas. |
| `AGRODECIDE_V2_CORS_ORIGINS` | Orígenes web permitidos por la API v2. |
| `PORT` | Puerto del servidor en Docker (8001 por defecto). |

La API v2 requiere un token Bearer para sus rutas protegidas. Las contraseñas se almacenan como hashes Argon2id; la API limita el acceso a fincas según la cuenta autenticada. El cliente conserva el token en memoria y utiliza `sessionStorage` para recuperar la sesión en la misma pestaña; el cierre de sesión lo elimina.

### Autorización basada en roles y manejo de errores

La API v2 diferencia la autenticación (identificar al usuario) de la autorización (determinar qué operaciones puede realizar).

| Operación sobre recursos autorizados | Agricultor | Consultor |
| --- | --- | --- |
| Iniciar sesión | Permitido | Permitido |
| Consultar fincas, parcelas y sensores | Permitido | Permitido |
| Consultar mediciones | Permitido | Permitido |
| Crear, modificar o eliminar dispositivos y mediciones | Permitido | HTTP 403 |
| Escrituras en los módulos agrícolas | Permitido | HTTP 403 |

La pertenencia a la finca se verifica independientemente del rol. El backend obtiene los roles de la identidad autenticada en PostgreSQL; no acepta un rol suministrado por el cliente como prueba de autorización. En [`agrodecide/v2.py`](agrodecide/v2.py), las operaciones protegidas de escritura pasan por `exigir_escritura()` de [`agrodecide/identidad_agricola.py`](agrodecide/identidad_agricola.py) antes de llegar al manejador correspondiente. Las solicitudes sin autenticación válida reciben HTTP 401; las escrituras denegadas por rol reciben HTTP 403 con el código `permiso_insuficiente`.

Para comprobar la autorización desde el cliente, iniciar sesión con `consultor01@agrodecide.co`, consultar la finca asignada y abrir **Sensores → Gestionar dispositivos y mediciones**. Seleccionar un despliegue activo, completar una medición válida y pulsar **Crear medición**. La interfaz informa `403 · No tienes permiso de escritura con este rol.` y el servidor rechaza la petición sin modificar los datos. El estado HTTP 403 se puede comprobar en Network (Red) del navegador. Con la cuenta `farmer01@agrodecide.co`, una medición válida puede registrarse correctamente.

La configuración local de Compose usa un único usuario de PostgreSQL para migraciones y runtime. La separación de credenciales para entornos más restrictivos se describe en [POSTGRES_ROLE_SEPARATION.md](docs/POSTGRES_ROLE_SEPARATION.md). El servidor WSGI y los puertos publicados están destinados al desarrollo local; no constituyen un despliegue de producción seguro.

## 7. Pruebas automatizadas

Las pruebas del backend incluyen unidades de dominio, dobles de casos de uso, integración WSGI, integración con PostgreSQL y validaciones de los módulos agrícolas. Las pruebas del frontend usan `node:test` y dobles del cliente HTTP.

### 7.1. Preparar una base de datos exclusiva para pruebas

No ejecutar las pruebas de integración sobre la base de datos principal: algunas pruebas crean, modifican y eliminan registros. Los comandos siguientes se ejecutan desde la raíz del repositorio en PowerShell, con Docker Compose activo y `.env` creado.

Instalar las dependencias:

```powershell
python -m pip install -r requirements-2.0.txt
python -m pip install coverage
```

Crear una base independiente (solo la primera vez):

```powershell
$cfg = Get-Content .env | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' } | ConvertFrom-StringData
docker compose exec db createdb -U $cfg.DB_USER agrodecide_ci_pruebas
```

Si la base `agrodecide_ci_pruebas` ya existe, no es necesario crearla nuevamente. Si se levantaron los servicios con un nombre de proyecto específico mediante `-p`, usar el mismo nombre en los comandos de Compose.

Configurar las variables de entorno en la terminal de pruebas:

```powershell
$cfg = Get-Content .env | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' } | ConvertFrom-StringData
$usuario = [uri]::EscapeDataString($cfg.DB_USER)
$clave = [uri]::EscapeDataString($cfg.DB_PASSWORD)
$env:AGRODECIDE_PG_DSN = "postgresql://${usuario}:${clave}@localhost:5432/agrodecide_ci_pruebas"
$env:AGRODECIDE_MIGRATION_DB_URL = "postgresql+psycopg://${usuario}:${clave}@localhost:5432/agrodecide_ci_pruebas"
$env:AGRODECIDE_TEST_CLEANUP_DSN = $env:AGRODECIDE_PG_DSN
$env:AGRODECIDE_JWT_SECRET = $cfg.JWT_SECRET
$env:AGRODECIDE_DEV_PASSWORD = $cfg.DEV_PASSWORD
```

Aplicar las migraciones:

```powershell
python -m alembic upgrade head
```

Cargar explícitamente los datos de referencia (catálogos, monedas y estados) antes de ejecutar las pruebas:

```powershell
@'
import os
import psycopg
from pathlib import Path

with psycopg.connect(os.environ["AGRODECIDE_PG_DSN"], autocommit=True) as conn:
    if conn.execute("SELECT current_database()").fetchone()[0] != "agrodecide_ci_pruebas":
        raise RuntimeError("Se requiere la base de datos exclusiva de pruebas.")
    conn.execute(Path("database/seeds/reference_data.sql").read_text(encoding="utf-8"))

print("Datos de referencia cargados correctamente.")
'@ | python -
```

Crear las cuentas y los datos sintéticos (incluido el consultor):

```powershell
python -m database.seeds.seed_dev_farmers
```

Mantener esta terminal abierta para conservar las variables exportadas. Si se trabaja en Linux o macOS, exportar las mismas variables con `export`, emplear la misma base de pruebas y ejecutar el bloque Python con un heredoc. El workflow de CI contiene una secuencia equivalente para Ubuntu.

### 7.2. Ejecutar el backend

```bash
python -m unittest discover -s tests -v
```

### 7.3. Ejecutar el frontend

```bash
python -m unittest discover -s tests -v
```

### 7.4. Generar cobertura del backend

```bash
python -m coverage erase
python -m coverage run --source=agrodecide -m unittest discover -s tests -v
python -m coverage report -m
python -m coverage html -d coverage-html
python -m coverage xml -o coverage.xml
```

Abrir `coverage-html/index.html` en el navegador. En PowerShell:

```powershell
Invoke-Item .\coverage-html\index.html
```

Los reportes pueden regenerarse en cualquier momento y no contienen una garantía de cobertura de todos los escenarios. No subir al repositorio archivos de cobertura generados localmente salvo que el equipo lo acuerde; CI los conserva como artefactos.

### 7.5. Pruebas de roles y autorización

La suite incluye seis pruebas unitarias y ocho pruebas de integración adicionales para la autorización en la API v2.

```bash
python -m unittest tests.unit.test_autorizacion_v2 -v
python -m unittest tests.integracion.test_roles_agricolas_v2 -v
```

| Comprobación | Prueba de integración |
| --- | --- |
| Inicio de sesión del consultor y finca asignada | `test_consultor_login_y_finca_asignada` |
| Lectura de sensores y mediciones | `test_consultor_lee_catalogo_y_mediciones` |
| Aislamiento de fincas ajenas | `test_consultor_no_lee_finca_ajena` |
| Creación de medición denegada | `test_consultor_no_puede_crear_medicion_403` |
| Modificación y eliminación denegadas | `test_consultor_no_puede_modificar_ni_eliminar_medicion_403` |
| Escrituras denegadas en otros módulos | `test_consultor_no_puede_escribir_en_otros_modulos` |
| Creación de medición por agricultor | `test_agricultor_puede_crear_medicion_201` |
| Solicitud sin token | `test_sin_token_no_puede_escribir_401` |

Las pruebas se encuentran en [`tests/integracion/test_roles_agricolas_v2.py`](tests/integracion/test_roles_agricolas_v2.py) y [`tests/unit/test_autorizacion_v2.py`](tests/unit/test_autorizacion_v2.py). El workflow de CI las descubre y ejecuta junto con las demás pruebas del backend.

### 7.6. Resultados de validación

| Indicador | Resultado |
| --- | --- |
| Suite base del backend | 79 pruebas aprobadas |
| Pruebas adicionales de autorización | 14 (6 unitarias y 8 de integración) |
| Suite del backend con autorización | 93 pruebas (79 + 14); ejecución local reportada como satisfactoria |
| Suite del frontend | 22 pruebas en la versión revisada; ejecución local reportada como satisfactoria |
| Inicio de sesión con consultor y error HTTP 403 | Comprobados desde el cliente web |
| Cobertura general de referencia de `agrodecide/` | 77 % antes de incorporar autorización |

La cobertura se calcula sobre `agrodecide/`; el reporte generado por CI para cada commit contiene la medición de esa versión.

Durante la preparación de CI se corrigieron siete funciones simuladas `start_response` para aceptar el argumento opcional `exc_info` exigido por la interfaz WSGI. También se incluyó la preparación explícita de los datos de referencia y de las cuentas de demostración para evitar ejecuciones aparentemente exitosas con clases de integración omitidas.

## 8. Trazabilidad del flujo principal

La siguiente tabla relaciona las tres historias del flujo principal con sus pruebas automatizadas en la API v2 y el cliente web.

| Historia del story map | Prueba automatizada | Archivo / alcance |
| --- | --- | --- |
| HU-02 — Inicio de sesión | `test_login_y_perfil_agricola` | [`tests/integracion/test_api_v2_agricola.py`](tests/integracion/test_api_v2_agricola.py): autenticación y perfil en la API agrícola con PostgreSQL. |
| HU-12 — Consulta y selección de fincas | `test_lista_solo_fincas_del_usuario` | [`tests/integracion/test_api_v2_agricola.py`](tests/integracion/test_api_v2_agricola.py): listado de las fincas asociadas al agricultor autenticado. |
| HU-04 — Catálogo de sensores | `test_consultor_lee_catalogo_y_mediciones` y `farm route isolation and empty arrays` | [`tests/integracion/test_roles_agricolas_v2.py`](tests/integracion/test_roles_agricolas_v2.py) y [`frontend/tests/agricola.test.js`](frontend/tests/agricola.test.js). |

La HU-12 también cuenta con las pruebas complementarias `test_consulta_finca_propia`, `test_consulta_parcelas_propias` y `test_no_puede_consultar_finca_de_otro_agricultor`, ubicadas en el mismo archivo de integración de la API v2.

## 9. Integración continua y control de versiones

El workflow [`ci.yml`](.github/workflows/ci.yml) define el job **Pruebas y construccion Docker**. Se activa en cada pull request y en cada push a `main`.

```mermaid
flowchart TD
    P[Pull request o push a main] --> E[Preparar PostgreSQL 17 y Python 3.12]
    E --> I[Instalar dependencias y migrar]
    I --> S[Cargar datos de referencia y cuentas de demostración]
    S --> T[Pruebas del backend con Coverage.py]
    T --> R[Verificar que no haya pruebas omitidas]
    R --> C[Generar y subir reporte de cobertura]
    C --> F[Pruebas del frontend con Node.js 22]
    F --> D[Construir imagen Docker sin publicarla]
    D --> V[Check aprobado]
```

Si una etapa falla, el job falla. El pipeline usa una base PostgreSQL temporal y credenciales ficticias exclusivas de CI; no necesita el `.env` personal del desarrollador. El paso de pruebas conserva el código de salida de la ejecución y rechaza las pruebas omitidas. La imagen se construye localmente en el runner mediante `docker build`, sin enviarse a ningún registro.

### Consultar el reporte de cobertura en GitHub

1. Abrir la pestaña [Actions](https://github.com/JuanDiegoMT/Ingesof2/actions/workflows/ci.yml).
2. Seleccionar una ejecución del workflow **Integracion continua**.
3. Revisar el job y sus etapas.
4. En **Artifacts**, descargar `reporte-cobertura`, que contiene el reporte HTML, `coverage.xml` y `resultados-pruebas.txt`.
5. Descomprimir el artefacto y abrir `coverage-html/index.html`.

La ejecución del workflow en el pull request fue reportada como satisfactoria. La insignia al inicio de este documento muestra el estado de `main` cuando el workflow está integrado en esa rama.

### Protección de la rama principal

El procedimiento de trabajo es crear una rama, realizar commits, abrir un pull request y esperar las comprobaciones de CI antes de integrar. La configuración requerida del ruleset es:

- Rama objetivo: `main` (estado activo).
- Requerir pull request antes de integrar cambios.
- Requerir el check **Pruebas y construccion Docker** en verde.
- Evitar bypass no autorizado, eliminaciones y force pushes.

La activación del ruleset requiere permisos administrativos del repositorio.

## 10. Organización del repositorio

```text
.
├── .github/workflows/       # Integración continua y publicación de imágenes
├── agrodecide/              # Dominio, seguridad, aplicación y API v2
├── backend/                 # Acceso a PostgreSQL
├── database/                # Esquema, restricciones, vistas y seeds
├── alembic/                 # Migraciones de base de datos
├── docker/                  # Scripts de inicialización y servidor
├── frontend/                # Cliente web y pruebas JavaScript
├── tests/                   # Pruebas unitarias y de integración Python
├── docs/                    # Documentación técnica y evidencias
├── ml/                      # Componentes de aprendizaje maquinal y RAG
├── Dockerfile               # Imagen multietapa del backend
├── .dockerignore            # Exclusiones del contexto de construcción
├── compose.yaml             # Servicios y volumen de Docker Compose
├── .env.example             # Plantilla de configuración
└── requirements-2.0.txt     # Dependencias Python del backend PostgreSQL
```

## 11. Documentación técnica

- [API agrícola v2](docs/API_V2_AGRICOLA.md): rutas de autenticación, fincas y módulos de gestión agrícola.
- [Documentación de base de datos](database/README.md): esquema y organización de la persistencia.
- [Diagrama entidad-relación](docs/db/ENTITY_RELATIONSHIP_DIAGRAM.md).
- [Diccionario de datos](docs/db/DATA_DICTIONARY.md).
- [Separación de privilegios PostgreSQL](docs/POSTGRES_ROLE_SEPARATION.md).
- [Contrato OpenAPI](openapi.yaml): documentación del contrato existente; no debe interpretarse como una descripción exhaustiva de todas las rutas v2.
