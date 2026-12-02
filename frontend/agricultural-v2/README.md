# AgroDecide — cliente agrícola v2

Cliente web independiente para la API agrícola v2. No reemplaza el cliente original de sensores en frontend/ ni reutiliza tokens de API v1.

## Requisitos

- Python 3.11 y dependencias del backend instaladas.
- PostgreSQL con el esquema y seeds del repositorio aplicados.
- Variables de entorno de PostgreSQL configuradas.
- AGRODECIDE_JWT_SECRET con al menos 32 bytes.
- Cuenta de agricultor con membresía en una finca.

## Arranque en PowerShell

Terminal 1, desde la raíz del repositorio:

~~~powershell
$env:AGRODECIDE_JWT_SECRET = "CAMBIA_POR_UN_SECRETO_DE_32_BYTES_O_MAS"
$env:AGRODECIDE_V2_CORS_ORIGINS = "http://127.0.0.1:8082,http://localhost:8082,http://127.0.0.1:8080,http://localhost:8080"
python -m agrodecide.v2 --puerto 8001
~~~

Terminal 2, desde la raíz:

~~~powershell
python -m http.server 8082 --directory frontend/agricultural-v2
~~~

Abre http://127.0.0.1:8082.

## URL del backend

Por defecto, el cliente usa http://127.0.0.1:8001. Para cambiarla, define window.AGRODECIDE_V2_API_URL antes de cargar app.js.

## CORS

El servidor agrícola v2 permite orígenes exactos declarados en AGRODECIDE_V2_CORS_ORIGINS. La configuración predeterminada permite localhost y 127.0.0.1 en el puerto 8080. No uses mode no-cors: el navegador no podría leer las respuestas.

## Alcance implementado

- Login con POST /api/v2/auth/login.
- Identidad y fincas con GET /api/v2/auth/me y GET /api/v2/farms.
- Selector de finca.
- Dashboard con parcelas, ciclos y resumen financiero por moneda.
- Consultas de ciclos, parcelas, cosechas, transacciones y rentabilidad por ciclo.
- Consulta de actividades y tareas, inventario, ventas y clientes.
- Consulta de sensores desplegados y últimas observaciones IoT.
- Mercado agrícola de solo lectura desde CSV SIPSA, con histórico y gráfico semanal.

## Seguridad

El token se conserva solo en memoria JavaScript y se envía mediante Authorization: Bearer. No se escribe en localStorage, sessionStorage ni cookies. Al recargar la página se debe iniciar sesión de nuevo. Un 401 invalida la sesión local. La autorización real y el aislamiento de datos corresponden al backend.

## Limitaciones

Esta primera iteración es de consulta. Los formularios de creación, edición y eliminación y los flujos de IA/RAG no están incluidos. Los importes nunca agregan monedas distintas: cada moneda se presenta por separado.