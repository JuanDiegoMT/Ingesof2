# Estado de implementación

Estado real por componente, al día de hoy. Leyenda: **Implementado** /
**Parcial** / **Solo esquema/doc** / **No implementado**.

| Componente | Estado | Notas |
|---|---|---|
| API REST (prototipo) | Implementado | Auth, sensores y mediciones sobre WSGI; contrato en `openapi.yaml` |
| Autenticación | Implementado | Registro/login; Argon2id (con respaldo argon2-cffi) y token firmado JWT HS256 |
| Persistencia SQLite | Implementado | `usuarios`, `sensores`, `mediciones` con integridad referencial |
| CRUD sensores/mediciones | Implementado | Create/read/update/delete con validación de dominio |
| Frontend web (cliente) | Implementado | HTML/CSS/JS plano que consume la API |
| Pruebas automatizadas | Implementado | 10 unit + 3 doubles + 6 API + 6 frontend; cobertura ~87% |
| Esquema PostgreSQL 2.0 | Solo esquema | `database/` validado en PG16 (T1..T7 PASS); sin adaptador ni API |
| Integración API ↔ PostgreSQL | No implementado | El runtime usa SQLite; faltan adaptador, servicios y endpoints |
| Seed de 5 granjeros | No implementado | Requiere el backend PostgreSQL |
| Migraciones Alembic | No implementado | Hoy el baseline es `database/migrations/0001_baseline.sql` (SQL plano) |
| Módulos de negocio 2.0 (fincas, cultivos, finanzas, inventario) | Solo esquema | Tablas definidas; sin servicios ni API |
| Frontend PWA (React/TS/Vite) | No implementado | No existe en el repo |
| LLM local (WebLLM/Qwen) | No implementado | No existe en el repo |
| RAG | No implementado | Tablas `ai.*` definidas; sin pipeline |
| MCP | No implementado | Tablas `ai.tool_*` definidas; sin servidor |
| Offline / sincronización (IndexedDB) | No implementado | Tablas `sync.*` definidas; sin cliente |
| ML (predicción) | Parcial | `ml/preparar_monteria.py`, `ml/evaluar.py`, datos SIPSA; experimental |

## Lo que ya está hecho (y sirve de base)

- Prototipo funcional con autenticación segura, CRUD validado y pruebas con
  buena cobertura.
- Capa de datos PostgreSQL de producción, ejecutada y validada.
- Documentación de arquitectura, base de datos y este seguimiento.

## Siguiente paso recomendado (Fase 1)

Construir el **adaptador PostgreSQL** detrás de la misma interfaz de
repositorio (para no romper el prototipo), establecer **migraciones** y el
**seed de 5 granjeros**, y migrar los casos de uso existentes. Solo cuando eso
pase sus pruebas se marca "Integración API ↔ PostgreSQL" como Implementado.
