# Mapa de dependencias

Dependencias entre módulos del prototipo y de la capa 2.0. Una flecha `A → B`
significa "A depende de B / lo usa".

## Prototipo (runtime actual)

```
__main__.py  →  http.py  →  aplicacion.py  →  dominio.py
                   │             │
                   │             └─────────→  repositorio.py  →  (SQLite)
                   └─────────────────────────→ seguridad.py
frontend/js/*  →  (API REST por HTTP)  →  http.py
tests/        →  dominio, aplicacion, http, repositorio, seguridad
frontend/tests/ → frontend/js/*
```

- `dominio.py` no depende de nadie (núcleo). Es el que más debe protegerse.
- `aplicacion.py` depende de `dominio` y de la interfaz de `repositorio`.
- `http.py` depende de `aplicacion` y `seguridad`.
- `repositorio.py` es el único que habla con SQLite.
- `frontend/` depende solo del **contrato** de la API (`openapi.yaml`), no del
  código del backend.

## Capa 2.0 (objetivo)

```
API REST / MCP  →  servicios de aplicación  →  adaptador PostgreSQL  →  database/ (PG16)
frontend PWA    →  (API REST)                                         
```

- El **adaptador PostgreSQL** reemplazará a `repositorio.py` detrás de la misma
  interfaz; `dominio` y `aplicacion` no deberían cambiar.
- Frontend, MCP y workers invocan los **mismos servicios de aplicación**; no
  reimplementan reglas de negocio.
- Sin dependencias circulares.

## Contratos que no se cambian en silencio

- `openapi.yaml` (contrato REST): cualquier cambio se versiona y se comunica.
- Interfaz de `repositorio` (puerto de datos): el adaptador PostgreSQL debe
  respetarla para no romper `aplicacion` ni las pruebas.
- Esquema `database/`: los cambios van por migración explícita, no por tablas
  duplicadas.
