-- Run explicitly as the warehouse administrator.
-- Dedicated login accounts must already exist.
-- Credentials are provisioned separately.
-- Connect to the intended warehouse database before execution.

BEGIN;

DO $$
DECLARE
    item record;
BEGIN
    FOR item IN
        SELECT * FROM (VALUES
            ('matchpoint_ingest_runtime', 'matchpoint_ingestion'),
            ('matchpoint_dbt_runtime', 'matchpoint_transformation'),
            ('matchpoint_loader_runtime', 'matchpoint_serving'),
            ('matchpoint_backend_runtime', 'matchpoint_serving')
        ) AS roles(login_name, role_name)
    LOOP
        IF NOT EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = item.login_name
              AND rolcanlogin
              AND NOT (
                  rolsuper OR rolcreatedb OR rolcreaterole
                  OR rolreplication OR rolbypassrls
              )
        ) THEN
            RAISE EXCEPTION 'UNSAFE_OR_MISSING_RUNTIME_LOGIN';
        END IF;

        IF NOT EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = item.role_name
              AND NOT (
                  rolcanlogin OR rolsuper OR rolcreatedb
                  OR rolcreaterole OR rolreplication OR rolbypassrls
              )
        ) THEN
            RAISE EXCEPTION 'UNSAFE_OR_MISSING_WAREHOUSE_ROLE';
        END IF;

        EXECUTE format(
            'GRANT %I TO %I WITH INHERIT FALSE, SET TRUE',
            item.role_name, item.login_name
        );

        IF EXISTS (
            WITH RECURSIVE reachable(oid) AS (
                SELECT oid FROM pg_roles
                WHERE rolname = item.login_name
                UNION
                SELECT m.roleid
                FROM pg_auth_members m
                JOIN reachable r ON m.member = r.oid
            )
            SELECT 1 FROM reachable r
            JOIN pg_roles p ON p.oid = r.oid
            WHERE p.rolname NOT IN (
                item.login_name, item.role_name
            )
        ) THEN
            RAISE EXCEPTION 'UNSAFE_RUNTIME_ROLE_MEMBERSHIP';
        END IF;

        EXECUTE format(
            'ALTER ROLE %I IN DATABASE %I SET role TO %L',
            item.login_name, current_database(), item.role_name
        );
    END LOOP;
END $$;

COMMIT;
