# AgroDecide — checkpoint de estabilidad (2026-12-02)

## Estado validado

Este checkpoint registra los resultados ejecutados localmente por el desarrollador en Windows/PowerShell contra PostgreSQL.

- Suite completa: **48 tests passed**, 33.254 s, sin fallos ni errores.
- Suite de rentabilidad: **2 tests passed**, 1.043 s.
- Pruebas legacy de API PostgreSQL: **8 tests passed**, 5.996 s.
- Separación de privilegios verificada:
  - `agro`: no puede crear objetos en `fin`.
  - `agro`: puede leer e insertar pagos.
  - `agro`: no puede eliminar pagos.
  - `agro_migrator`: puede crear objetos en `fin`.

Los resultados anteriores son evidencia reportada por el desarrollador; no equivalen a una ejecución de CI reproducible desde GitHub.

## Arquitectura de datos preservada

- PostgreSQL es el backend relacional objetivo para la API agrícola v2.
- `agro_migrator` se reserva para Alembic y limpieza controlada de fixtures.
- `agro` es la credencial de runtime de la API y mantiene privilegios limitados.
- La implementación SQLite existente se conserva; este checkpoint no la elimina ni declara terminada su retirada.
- El directorio local `trying MLmobile/` queda fuera del alcance y no debe borrarse ni modificarse como parte de este checkpoint.

Guía de roles: [POSTGRES_ROLE_SEPARATION.md](POSTGRES_ROLE_SEPARATION.md).

## Estado de frontend

El archivo actual `frontend/index.html` corresponde al cliente de monitoreo: login, listado/creación de sensores y cierre de sesión. No presenta todavía el flujo agrícola v2 completo.

La API agrícola está documentada en [API_V2_AGRICOLA.md](API_V2_AGRICOLA.md), con autenticación, fincas, parcelas, cultivos, ciclos, cosechas, transacciones, clientes, ventas, pagos, rentabilidad, actividades, tareas e inventario.

Por tanto, el backend tiene una línea base de pruebas de integración aprobada, pero todavía no se debe declarar validado el recorrido end-to-end de un agricultor desde la interfaz gráfica.

## Pendientes antes de una versión candidata

1. Sincronizar con cuidado el repositorio local, revisando primero `git status` y conservando cambios locales.
2. Confirmar qué commit contiene el checkpoint de rentabilidad y si está integrado en `main`.
3. Implementar o conectar pantallas agrícolas v2 en el frontend; no sustituir el cliente de sensores sin una decisión explícita.
4. Añadir pruebas E2E de navegador para login, aislamiento entre agricultores, ciclo de cultivo, cosecha, egresos, venta, pagos parciales y rentabilidad multimoneda.
5. Ejecutar CI desde un entorno limpio y guardar el resultado reproducible.
6. Crear el tag `v0.3.0-postgres-stable` únicamente sobre el commit exacto que tenga el código y la documentación validados.

## Regla de versionado

No etiquetar `main` como estable mientras el commit probado no esté integrado allí. El tag debe apuntar al SHA validado, no simplemente al último commit visible en GitHub.
