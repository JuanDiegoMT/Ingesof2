# Prototipo 2 — AgroDecide: aportes individuales del equipo

**Proyecto de aula · Prototipo 2 — Sistema probado e integrado (cliente web + backend)**
Ingeniería de Software II (2016702) · Ingeniería de Sistemas y Computación ·
Universidad Nacional de Colombia, Sede Bogotá · 2026-II

| Integrante | Documento | Rol en el equipo (Prototipo 2) |
| --- | --- | --- |
| Integrante 1: Juan Diego Mendoza Torres | por completar | Cliente — vistas y estados de interfaz |
| Integrante 2: Sergio Tovar Vásquez | por completar | Cliente — núcleo HTTP, autenticación y pruebas del cliente |
| Integrante 3: Oscar Daniel Aguas Quiroz | por completar | Backend — pruebas unitarias y con dobles |
| Integrante 4: Nicolás Arturo Jaramillo Garrido | por completar | Integración, cobertura y trazabilidad |
| Integrante 5: Jorge Andrés Hernández García | por completar | Depuración, mejoras, repositorio y video |

Grupo: *por completar* · Repositorio: <https://github.com/JuanDiegoMT/Ingesof2>
(etiqueta `v0.2.0`) · Video de demostración: *por completar*

> Esta tabla debe coincidir con el historial real de commits y pull requests del
> repositorio, como exige la rúbrica del Prototipo 2 (secciones 8 y 9 de la guía).
> Los números de PR marcados como `#__` se completan con los reales al momento
> de la entrega.

---

## 1. Resumen del trabajo del equipo

En el Prototipo 1 el backend quedó diseñado y protegido. En el Prototipo 2 un
cliente web real consume la API de punta a punta y el equipo demuestra, con
pruebas automáticas, que el sistema funciona. El backend administra sensores y
mediciones de humedad del suelo, con autenticación JWT y autorización por roles
(agricultor y administrador); el cliente web en HTML/CSS/JavaScript inicia sesión,
guarda el token en memoria y recorre el flujo principal contra el backend.

El trabajo se repartió en cinco frentes, uno por integrante, cada uno en su propia
rama y con un Pull Request revisado por otro compañero antes de fusionar a `main`.

---

## 2. Integrante 1 — Juan Diego Mendoza Torres

**Área: Cliente, vistas y estados de interfaz · Rama `cliente-vistas`**

Construyó la parte visible de la integración cliente–backend (criterio de
Integración de la rúbrica).

- Pantalla de **inicio de sesión** (`frontend/index.html`) y pantalla **principal**
  (`frontend/app.html`) con los estilos en `frontend/css/styles.css`.
- Vistas del flujo principal de sensores en `frontend/js/sensores.js`
  (viewmodel `SensoresViewModel`): **listar** sensores, **ver detalle**, **crear**
  y una operación adicional (**eliminar**), siempre contra el backend real.
- Helpers de estado de interfaz en `frontend/js/estados.js`: cada pantalla muestra
  **cargando, vacío, error y éxito**.
- Respetó la arquitectura acordada: la vista no llama directamente a la API, sino
  que habla con el viewmodel y el repositorio del cliente.

**Evidencia:** rama `cliente-vistas` · PR #__ · commits de HTML, CSS y las vistas
de sensores y estados.

---

## 3. Integrante 2 — Sergio Tovar Vásquez

**Área: Cliente, núcleo HTTP, autenticación y pruebas del cliente · Rama `cliente-core`**

Implementó el núcleo que conecta el cliente con el backend y las pruebas del
cliente (criterios de Integración lógica y Pruebas del cliente).

- `frontend/js/config.js`: la **URL del backend se lee de configuración**
  (`AGRO_BACKEND_URL`), no está escrita dentro de la lógica.
- `frontend/js/api.js`: cliente HTTP (`HttpClient`) que **guarda el token en
  memoria** y lo envía en `Authorization: Bearer`; maneja de forma centralizada
  **401 → lleva al inicio de sesión** y **403 → muestra mensaje de permiso
  insuficiente**.
- `frontend/js/auth.js`: servicio de autenticación (`AuthService`) con registro,
  inicio de sesión y cierre de sesión; la vista no llama directamente a la API.
- **Pruebas del cliente** (Node.js, sin red, con dobles de `fetch`):
  - `frontend/tests/auth.test.js`: 2 unitarias de la lógica de presentación
    (lista vacía → estado `vacío`; error de red → estado `error`).
  - `frontend/tests/api.test.js`: 2 de integración del cliente HTTP (respuesta 200
    bien mapeada y 401 bien manejado que dispara `onNoAutenticado`).

**Evidencia:** rama `cliente-core` · PR #1 (`f7521f8`) · commits de `config.js`,
`api.js`, `auth.js` y las pruebas del cliente.

---

## 4. Integrante 3 — Oscar Daniel Aguas Quiroz

**Área: Backend, pruebas unitarias y con dobles · Rama `pruebas-backend`**

Escribió las pruebas del backend que no dependen del cliente (criterio de Pruebas
del backend, parte unitaria y de dobles).

- **10 pruebas unitarias del dominio** en `tests/unit/test_dominio.py`, con
  estructura AAA y nombres descriptivos, sobre las reglas de `Sensor`, `Medicion`
  y las credenciales: casos límite (profundidad mínima exacta, humedad en los
  límites) y casos de error (campo extra, humedad sobre 100, instante sin zona
  horaria, `sensor_id` booleano, contraseña corta).
- **3 pruebas de casos de uso con dobles** en `tests/doubles/test_casos_uso.py`
  (mocks del repositorio), verificando interacciones: que **no se guarda nada si
  una validación de dominio falla**, que `guardar` delega una sola vez con el
  recurso de dominio, y que un inicio de sesión con contraseña incorrecta devuelve
  401 sin emitir token.

**Evidencia:** rama `pruebas-backend` · PR #2 (`9f18d9b`) · commits de
`tests/unit/` y `tests/doubles/`.

---

## 5. Integrante 4 — Nicolás Arturo Jaramillo Garrido

**Área: Integración de la API, cobertura y trazabilidad · Rama `cobertura-trazabilidad`**

Aseguró las pruebas de integración de la API, la cobertura y la trazabilidad
(criterios de Pruebas de integración, Cobertura y Trazabilidad).

- **6 pruebas de integración de la API** en `tests/test_api.py`, que levantan la
  aplicación WSGI con una base SQLite temporal y hacen peticiones HTTP reales,
  cubriendo los códigos **201, 200, 400, 401, 403 y 404** (además de 204, 405 y
  409 del contrato), con validación del formato uniforme de error.
- **Cobertura:** ejecución con `coverage`, generación del **reporte HTML** en
  `docs/cobertura/` y verificación de la meta de **≥ 70 % en dominio y
  aplicación** (se alcanzó 96 % en dominio y 98 % en aplicación; 83 % total), con
  el párrafo de análisis de la parte menos cubierta.
- **Tabla de trazabilidad** en `docs/trazabilidad.md`: tres historias de usuario
  del P1 (HU-01, HU-02 y una de permisos) conectadas con su criterio
  Given-When-Then y la prueba que lo verifica.

**Evidencia:** rama `cobertura-trazabilidad` · PR #__ · pruebas de integración,
reporte de cobertura y documento de trazabilidad.

---

## 6. Integrante 5 — Jorge Andrés Hernández García

**Área: Depuración, mejoras, repositorio y video · Rama `depuracion-docs`**

Hizo la validación con breakpoints, las mejoras desde el P1, la documentación del
repositorio y la coordinación de la entrega (criterios de Breakpoints, Mejoras/repo
y Video).

- **Validación con breakpoints** (`docs/breakpoints.md`): recorrido de 3 flujos
  (inicio de sesión, crear recurso y acceso rechazado) con 10 breakpoints
  repartidos entre cliente y backend, incluyendo uno **condicional** y un
  **logpoint**; depuración de una prueba; y un **hallazgo** documentado con su
  corrección, commit y prueba que lo evita. Incluye la tabla de puntos de
  validación.
- **Mejoras desde el P1** (`docs/mejoras-p1.md`): tabla observación → cambio →
  commit/PR, con la revisión del estado de `openapi.yaml`.
- **README** actualizado a Prototipo 2: cómo ejecutar backend y cliente en local,
  variables de entorno con ejemplos, **un comando para todas las pruebas** y otro
  para la **cobertura**.
- **Coordinación de la entrega** (`docs/entrega-p2.md`): tabla de aportes
  individuales, pasos para la etiqueta `v0.2.0` y guion del video (con al menos
  dos integrantes explicando).

**Evidencia:** rama `depuracion-docs` · PR #__ · commits de `docs/breakpoints.md`,
`docs/mejoras-p1.md`, `docs/cobertura/`, `docs/entrega-p2.md` y `README.md`.

---

## 7. Tabla resumen de aportes individuales

| Integrante | Qué hizo | Evidencia (rama / PR / commits) |
| --- | --- | --- |
| Juan Diego Mendoza Torres | Vistas del cliente (login, principal) y estados de interfaz | `cliente-vistas` / PR #__ |
| Sergio Tovar Vásquez | Cliente HTTP, autenticación y pruebas del cliente | `cliente-core` / PR #1 (`f7521f8`) |
| Oscar Daniel Aguas Quiroz | Pruebas unitarias del dominio y con dobles del backend | `pruebas-backend` / PR #2 (`9f18d9b`) |
| Nicolás Arturo Jaramillo Garrido | Pruebas de integración de la API, cobertura y trazabilidad | `cobertura-trazabilidad` / PR #__ |
| Jorge Andrés Hernández García | Breakpoints, mejoras desde el P1, README y coordinación/video | `depuracion-docs` / PR #__ |

---

## 8. Nota sobre la tecnología

El Prototipo 2 usa la misma base del Prototipo 1 implementada en el repositorio:
backend en **Python con servidor WSGI de la biblioteca estándar y SQLite**, y
cliente web en **HTML, CSS y JavaScript** (sin framework), con pruebas del cliente
en **Node.js**. El contrato de la API se mantiene en `openapi.yaml` y se publica
desde el backend en ejecución.
