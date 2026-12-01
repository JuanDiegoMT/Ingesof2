-- =====================================================================
-- Migración 0001 — línea base del esquema AgroDecide
-- Aplica el esquema completo, índices, reglas transversales, vistas y
-- catálogos en orden. Los cambios posteriores van en 0002_*.sql, etc.
-- Uso (desde la raíz del repo):  psql -d agrodecide -f database/migrations/0001_baseline.sql
-- =====================================================================
\ir ../schema.sql
\ir ../indexes.sql
\ir ../constraints.sql
\ir ../views.sql
\ir ../seeds/reference_data.sql
