-- Run in a transaction after config/postgres/runtime-privileges.sql on a disposable DB.
CREATE SCHEMA private_probe;
CREATE TABLE private_probe.records (id integer);
SET LOCAL ROLE app_runtime;

DO $verification$
BEGIN
    IF has_schema_privilege(current_user, 'public', 'CREATE') OR
       has_schema_privilege(current_user, 'private_probe', 'USAGE') OR
       has_table_privilege(current_user, 'public.alembic_version', 'UPDATE') THEN
        RAISE EXCEPTION 'Runtime role has excessive privileges';
    END IF;
    INSERT INTO public.tasks (id, owner_id, title, status, created_at, updated_at)
        VALUES ('b9f940c7-10d8-49cd-9a5c-cd5388ef12af', 'privilege-probe', 'Verification', 'pending', now(), now());
    UPDATE public.tasks SET status = 'done' WHERE owner_id = 'privilege-probe';
    IF NOT EXISTS (SELECT FROM public.tasks WHERE owner_id = 'privilege-probe' AND status = 'done') THEN
        RAISE EXCEPTION 'Expected legitimate runtime DML';
    END IF;
    DELETE FROM public.tasks WHERE owner_id = 'privilege-probe';
    BEGIN
        CREATE TABLE public.disallowed_probe (id integer);
        RAISE EXCEPTION 'Runtime role unexpectedly created a table';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
        ALTER TABLE public.tasks ADD COLUMN disallowed_probe integer;
        RAISE EXCEPTION 'Runtime role unexpectedly changed the schema';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END
$verification$;

RESET ROLE;
