# AGENTS.md — Guía de trabajo para AgroDecide

Este documento coordina el trabajo (humano y de agentes de IA) sobre el
repositorio. Léelo antes de implementar o modificar cualquier cosa, junto con
el skill de ingeniería en `.cursor/skills/fornow/SKILL.md` (o
`.claude/skills/fornow/`).

## Cómo se trabaja aquí

1. Antes de tocar nada: `git status`, identificar rama y último commit, leer el
   código y las pruebas del área que se va a cambiar, y correr la línea base de
   pruebas.
2. Flujo por tarea: **planear → prueba primero → implementar → revisar →
   verificar → documentar**.
3. Una tarea = archivos y módulos bien delimitados. Si dos tareas tocan el
   mismo módulo, se coordinan o se usan ramas/worktrees aislados.
4. Trabajo en rama + Pull Request; **merge a `main` revisado por otro
   integrante**. No se hace `push --force` ni se borran ramas sin acuerdo.

## Qué NO se hace

- Borrar módulos, pruebas o constraints que funcionan para que algo "pase".
- Reemplazar funcionalidad real por mocks en código de producción.
- Marcar algo "completo" sin evidencia ejecutable (ver Definición de Hecho).
- Clasificar como "API implementada" algo que solo existe en SQL.
- Exponer contraseñas, hashes o secretos en respuestas, logs o archivos.

## Propiedad de módulos

| Módulo / carpeta | Responsabilidad | Dueño (rol) |
|---|---|---|
| `agrodecide/dominio.py` | Entidades y reglas (`Sensor`, `Medicion`, validadores) | Dominio |
| `agrodecide/aplicacion.py` | Casos de uso / servicios de aplicación | Aplicación |
| `agrodecide/repositorio.py` | Persistencia SQLite (usuarios, sensores, mediciones) | Datos |
| `agrodecide/seguridad.py` | Argon2id + tokens firmados (JWT HS256) | Seguridad |
| `agrodecide/http.py`, `__main__.py` | Enrutado WSGI y servidor | API |
| `frontend/` | Cliente web (HTML/CSS/JS) que consume la API | Frontend |
| `database/` | Esquema PostgreSQL de producción (2.0) | Datos |
| `ml/` | Preparación y evaluación de modelos | ML |
| `tests/`, `frontend/tests/` | Pruebas automatizadas | Calidad |

## Cómo correr el proyecto

```bash
# Backend (SQLite, prototipo)
python -m agrodecide

# Pruebas backend
python -m unittest discover -s tests -v
python -m coverage run -m unittest discover -s tests && python -m coverage report

# Pruebas frontend
node --test frontend/tests/*.test.js

# Base de datos PostgreSQL (2.0)
createdb agrodecide
psql -d agrodecide -f database/migrations/0001_baseline.sql
psql -d agrodecide -f database/tests/validate.sql   # T1..T7 = PASS
```

## Definición de Hecho

Una funcionalidad está completa solo cuando su comportamiento es reproducible,
sus pruebas se ejecutaron con éxito de verdad (no solo imprimen PASS), su
autorización y concurrencia están resueltas, su frontend está conectado cuando
aplica, sus limitaciones están documentadas, y lo que ya funcionaba sigue
funcionando. Un archivo que existe, un HTTP 200 o un dashboard bonito **no**
son evidencia de implementación.

## Documentos de seguimiento

- `docs/architecture/ARCHITECTURE.md` — arquitectura actual y objetivo.
- `docs/implementation/IMPLEMENTATION_STATUS.md` — estado real por componente.
- `docs/implementation/DEPENDENCY_MAP.md` — dependencias entre módulos.
- `docs/testing/TEST_MATRIX.md` — escenarios de prueba y su estado.
- `docs/testing/TEST_RESULTS.md` — evidencia de ejecución.
