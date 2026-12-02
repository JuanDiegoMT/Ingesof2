# Cobertura de pruebas — AgroDecide P2

El reporte HTML completo está en [`html/index.html`](html/index.html). Se generó
sobre el paquete `agrodecide` ejecutando toda la suite de pruebas del backend.

## Cómo reproducirlo

```bash
py -m coverage run --source=agrodecide -m unittest discover -s tests
py -m coverage report -m
py -m coverage html -d docs/cobertura/html
```

(En Linux/macOS use `python3` en lugar de `py`.)

## Resultado

Cobertura de líneas ejecutables (sentencias) de la suite completa del backend.
Las pruebas de `tests/integracion/` (PostgreSQL) se saltan sin servidor y no
cambian estas cifras.

| Módulo | Sentencias | Cubierto |
|---|---|---|
| `agrodecide/dominio.py` | 59 | **97 %** |
| `agrodecide/aplicacion.py` | 40 | **98 %** |
| `agrodecide/repositorio.py` | 71 | 96 % |
| `agrodecide/http.py` | 107 | 87 % |
| `agrodecide/seguridad.py` | 87 | 70–80 % (según el entorno, ver abajo) |
| `agrodecide/__main__.py` | 51 | 47 % |

**Dominio y aplicación superan el umbral del 70 % exigido** (97 % y 98 %).

## Análisis de la parte menos cubierta

La menor cobertura está en `agrodecide/__main__.py` (47 %) y en `agrodecide/seguridad.py`.

- `__main__.py` concentra el **arranque por línea de comandos**: el parser de
  argumentos, el comando interactivo `crear-admin` (que pide la contraseña con
  `getpass`) y `make_server`. Son ramas que requieren una terminal o un socket,
  difíciles de cubrir con pruebas unitarias y de bajo riesgo lógico. La función
  importante, `crear_app()`, sí se ejercita en cada prueba de integración.
- En `seguridad.py`, las líneas sin cubrir pertenecen sobre todo a la ruta
  `HashArgon2` que usa `libargon2` del sistema vía `ctypes`. En el entorno de
  pruebas (Windows sin `libargon2`) se ejecuta la ruta `HashArgon2CFFI`, de modo
  que la otra implementación queda sin recorrer. Ambas producen el mismo formato
  `$argon2id$...` y la ruta activa sí está cubierta. Por eso el porcentaje de
  `seguridad.py` depende del equipo: **70 %** en Windows (ruta `argon2-cffi`) y
  **80 %** en Linux con `libargon2` instalada (ruta `ctypes`).
- `__main__.py` ganó cinco sentencias con la selección de motor de base de datos
  (`AGRODECIDE_DB_BACKEND=postgres`), que solo se ejecuta con PostgreSQL disponible.
- Pruebas que faltarían: en dominio, un texto vacío o más largo que el máximo (línea 25) y el
  correo con formato inválido (línea 81); en aplicación, un token válido cuyo
  usuario ya no existe (línea 28).

Conclusión: el código con reglas de negocio (dominio, casos de uso,
persistencia, controlador HTTP) está ampliamente cubierto; lo no cubierto es
plumbing de arranque y una implementación alternativa de hash seleccionada en
tiempo de ejecución.
