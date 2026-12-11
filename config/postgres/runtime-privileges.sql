-- Run as database administrator on a dedicated database with tasks migrated.
-- Provision LOGIN passwords or client certificates out of band before connecting.
CREATE ROLE app_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.tasks TO app_runtime;
-- The migrator owns its schema/tables and runs Alembic separately. Keep alembic_version private.
