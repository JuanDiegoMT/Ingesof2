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

| Módulo | Sentencias | Cubierto |
|---|---|---|
| `agrodecide/dominio.py` | 53 | **96 %** |
| `agrodecide/aplicacion.py` | 40 | **98 %** |
| `agrodecide/repositorio.py` | 71 | 96 % |
| `agrodecide/http.py` | 107 | 87 % |
| `agrodecide/seguridad.py` | 87 | 70 % |
| `agrodecide/__main__.py` | 46 | 48 % |
| **TOTAL** | **404** | **83 %** |

**Dominio y aplicación superan el umbral del 70 % exigido** (96 % y 98 %).

## Análisis de la parte menos cubierta

La menor cobertura está en `agrodecide/__main__.py` (48 %) y en la mitad inferior
de `agrodecide/seguridad.py` (70 %).

- `__main__.py` concentra el **arranque por línea de comandos**: el parser de
  argumentos, el comando interactivo `crear-admin` (que pide la contraseña con
  `getpass`) y `make_server`. Son ramas que requieren una terminal o un socket,
  difíciles de cubrir con pruebas unitarias y de bajo riesgo lógico. La función
  importante, `crear_app()`, sí se ejercita en cada prueba de integración.
- En `seguridad.py`, las líneas sin cubrir pertenecen sobre todo a la ruta
  `HashArgon2` que usa `libargon2` del sistema vía `ctypes`. En el entorno de
  pruebas (Windows sin `libargon2`) se ejecuta la ruta `HashArgon2CFFI`, de modo
  que la otra implementación queda sin recorrer. Ambas producen el mismo formato
  `$argon2id$...` y la ruta activa sí está cubierta.

Conclusión: el código con reglas de negocio (dominio, casos de uso,
persistencia, controlador HTTP) está ampliamente cubierto; lo no cubierto es
plumbing de arranque y una implementación alternativa de hash seleccionada en
tiempo de ejecución.
