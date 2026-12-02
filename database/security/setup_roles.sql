-- AgroDecide PostgreSQL role separation.
-- Run once as a PostgreSQL administrator against database agrodecide:
--   psql -U postgres -h localhost -p 5432 -d agrodecide -f database/security/setup_roles.sql
-- Then enable login and set a password interactively:
--   ALTER ROLE agro_migrator LOGIN;
--   \password agro_migrator

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'agro_migrator') THEN
        CREATE ROLE agro_migrator NOLOGIN;
    END IF;
END
$$;

GRANT CONNECT, CREATE ON DATABASE agrodecide TO agro_migrator;
GRANT USAGE, CREATE ON SCHEMA public TO agro_migrator;
GRANT CONNECT ON DATABASE agrodecide TO agro;

-- Also supports a fresh database before the first Alembic upgrade.
CREATE SCHEMA IF NOT EXISTS iam;
CREATE SCHEMA IF NOT EXISTS farm;
CREATE SCHEMA IF NOT EXISTS crop;
CREATE SCHEMA IF NOT EXISTS monitor;
CREATE SCHEMA IF NOT EXISTS env;
CREATE SCHEMA IF NOT EXISTS iot;
CREATE SCHEMA IF NOT EXISTS calib;
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS fin;
CREATE SCHEMA IF NOT EXISTS inv;
CREATE SCHEMA IF NOT EXISTS ai;
CREATE SCHEMA IF NOT EXISTS sync;
CREATE SCHEMA IF NOT EXISTS dq;
CREATE SCHEMA IF NOT EXISTS prototipo;

-- The migration role owns application schemas and all their existing objects.
DO $$
DECLARE
    s RECORD;
    o RECORD;
BEGIN
    FOR s IN
        SELECT nspname
          FROM pg_namespace
         WHERE nspname IN (
            'iam','farm','crop','monitor','env','iot','calib',
            'ops','fin','inv','ai','sync','dq','prototipo'
         )
    LOOP
        EXECUTE format('ALTER SCHEMA %I OWNER TO agro_migrator', s.nspname);

        FOR o IN
            SELECT c.relname, c.relkind
              FROM pg_class c
              JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = s.nspname
               AND c.relkind IN ('r','p','v','m','S')
             ORDER BY CASE WHEN c.relkind IN ('r','p') THEN 1
                           WHEN c.relkind IN ('v','m') THEN 2
                           ELSE 3 END
        LOOP
            IF o.relkind IN ('r','p') THEN
                EXECUTE format('ALTER TABLE %I.%I OWNER TO agro_migrator', s.nspname, o.relname);
            ELSIF o.relkind = 'v' THEN
                EXECUTE format('ALTER VIEW %I.%I OWNER TO agro_migrator', s.nspname, o.relname);
            ELSIF o.relkind = 'm' THEN
                EXECUTE format('ALTER MATERIALIZED VIEW %I.%I OWNER TO agro_migrator', s.nspname, o.relname);
            ELSIF o.relkind = 'S' THEN
                EXECUTE format('ALTER SEQUENCE %I.%I OWNER TO agro_migrator', s.nspname, o.relname);
            END IF;
        END LOOP;
    END LOOP;

    -- Trigger functions and other routines are also migration-owned.
    FOR o IN
        SELECT n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) AS args
          FROM pg_proc p
          JOIN pg_namespace n ON n.oid = p.pronamespace
         WHERE n.nspname IN (
            'iam','farm','crop','monitor','env','iot','calib',
            'ops','fin','inv','ai','sync','dq','prototipo'
         )
           AND p.prokind = 'f'
    LOOP
        EXECUTE format(
            'ALTER FUNCTION %I.%I(%s) OWNER TO agro_migrator',
            o.nspname, o.proname, o.args
        );
    END LOOP;
END
$$;

-- Alembic's version table is in public and must be writable by the migration role.
DO $$
BEGIN
    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        ALTER TABLE public.alembic_version OWNER TO agro_migrator;
    END IF;
END
$$;

-- Runtime role: connect, resolve schemas, and perform application DML only.
GRANT USAGE ON SCHEMA
    iam, farm, crop, monitor, env, iot, calib, ops, fin, inv, ai, sync, dq, prototipo
TO agro;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA
    iam, farm, crop, monitor, env, iot, calib, ops, fin, inv, ai, sync, dq, prototipo
TO agro;

GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA
    iam, farm, crop, monitor, env, iot, calib, ops, fin, inv, ai, sync, dq, prototipo
TO agro;

-- Remove schema/database creation privileges from the runtime account.
REVOKE CREATE ON DATABASE agrodecide FROM agro;
REVOKE CREATE ON SCHEMA public FROM agro;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA
    iam, farm, crop, monitor, env, iot, calib, ops, fin, inv, ai, sync, dq, prototipo
FROM agro;

-- Future objects created by Alembic inherit the same runtime permissions.
DO $$
DECLARE
    schema_name TEXT;
BEGIN
    FOREACH schema_name IN ARRAY ARRAY[
        'iam','farm','crop','monitor','env','iot','calib',
        'ops','fin','inv','ai','sync','dq','prototipo'
    ]
    LOOP
        EXECUTE format(
            'ALTER DEFAULT PRIVILEGES FOR ROLE agro_migrator IN SCHEMA %I '
            'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO agro',
            schema_name
        );
        EXECUTE format(
            'ALTER DEFAULT PRIVILEGES FOR ROLE agro_migrator IN SCHEMA %I '
            'GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO agro',
            schema_name
        );
    END LOOP;
END
$$;

COMMIT;
