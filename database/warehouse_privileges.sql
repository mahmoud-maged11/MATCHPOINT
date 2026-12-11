-- MATCHPOINT warehouse privilege policy.
-- Execute as the migration administrator.
-- Login credentials and role membership are provisioned separately.

BEGIN;

DO $$
DECLARE
    role_name text;
BEGIN
    FOREACH role_name IN ARRAY ARRAY[
        'matchpoint_ingestion',
        'matchpoint_transformation',
        'matchpoint_serving'
    ]
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_roles WHERE rolname = role_name
        ) THEN
            EXECUTE format(
                'CREATE ROLE %I NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS',
                role_name
            );
        END IF;

        IF EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = role_name
            AND (
                rolcanlogin OR rolsuper OR rolcreatedb
                OR rolcreaterole OR rolreplication OR rolbypassrls
            )
        ) THEN
            RAISE EXCEPTION 'UNSAFE_WAREHOUSE_ROLE';
        END IF;
    END LOOP;
END $$;

GRANT USAGE ON SCHEMA bronze
TO matchpoint_ingestion, matchpoint_transformation;

GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA bronze
TO matchpoint_ingestion;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA bronze
TO matchpoint_ingestion;

GRANT SELECT
ON ALL TABLES IN SCHEMA bronze
TO matchpoint_transformation;

GRANT USAGE, CREATE ON SCHEMA silver, gold
TO matchpoint_transformation;

GRANT USAGE ON SCHEMA gold
TO matchpoint_serving;

GRANT SELECT ON ALL TABLES IN SCHEMA gold
TO matchpoint_serving;

ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
GRANT SELECT, INSERT, UPDATE ON TABLES
TO matchpoint_ingestion;

ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
GRANT USAGE, SELECT ON SEQUENCES
TO matchpoint_ingestion;

ALTER DEFAULT PRIVILEGES IN SCHEMA bronze
GRANT SELECT ON TABLES
TO matchpoint_transformation;

ALTER DEFAULT PRIVILEGES
FOR ROLE matchpoint_transformation IN SCHEMA gold
GRANT SELECT ON TABLES
TO matchpoint_serving;


-- Operational evidence exposes a boolean decision, never Bronze rows.
GRANT USAGE ON SCHEMA matchpoint_evidence
TO matchpoint_serving;

GRANT EXECUTE ON FUNCTION
    matchpoint_evidence.verify_operational_runs(uuid[]),
    matchpoint_evidence.verify_operational_runs_v3(uuid[]),
    matchpoint_evidence.verify_operational_runs_v4(uuid[])
TO matchpoint_serving;

-- Migration registry is administrator-managed.
-- Transformation may inspect applied versions, never mutate the registry.
GRANT SELECT (version)
ON TABLE public.matchpoint_schema_migrations
TO matchpoint_transformation;

COMMIT;
