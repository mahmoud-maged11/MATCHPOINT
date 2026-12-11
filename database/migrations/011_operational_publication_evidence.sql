BEGIN;

DO $role$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'matchpoint_evidence_owner'
    ) THEN
        CREATE ROLE matchpoint_evidence_owner
            NOLOGIN NOINHERIT NOSUPERUSER
            NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'matchpoint_evidence_owner'
          AND (
              rolcanlogin OR rolinherit OR rolsuper
              OR rolcreatedb OR rolcreaterole
              OR rolreplication OR rolbypassrls
          )
    ) THEN
        RAISE EXCEPTION 'UNSAFE_EVIDENCE_OWNER';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_auth_members m
        WHERE m.roleid = (
            SELECT oid FROM pg_catalog.pg_roles
            WHERE rolname = 'matchpoint_evidence_owner'
        )
        OR m.member = (
            SELECT oid FROM pg_catalog.pg_roles
            WHERE rolname = 'matchpoint_evidence_owner'
        )
    ) THEN
        RAISE EXCEPTION 'UNEXPECTED_EVIDENCE_OWNER_MEMBER';
    END IF;
END
$role$;

GRANT USAGE ON SCHEMA bronze
TO matchpoint_evidence_owner;

GRANT SELECT (
    run_id, source_name, collection_scope,
    status, started_at, finished_at,
    contract_version, hash_version, metadata
)
ON bronze.collection_runs
TO matchpoint_evidence_owner;

CREATE SCHEMA matchpoint_evidence
AUTHORIZATION matchpoint_evidence_owner;

REVOKE ALL ON SCHEMA matchpoint_evidence FROM PUBLIC;

CREATE FUNCTION matchpoint_evidence.verify_operational_runs(
    requested_ids uuid[]
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $function$
    WITH expected(source_name, collection_scope) AS (
        VALUES
            ('wuzzuf', 'default'),
            ('forasna', 'default'),
            ('egyincs', 'jobs'),
            ('egyincs', 'lp_course'),
            ('itida', 'default'),
            ('nti', 'default'),
            ('devpost', 'default')
    ),
    valid AS (
        SELECT r.run_id, r.source_name, r.collection_scope
        FROM bronze.collection_runs AS r
        JOIN expected AS e
          ON e.source_name = r.source_name
         AND e.collection_scope = r.collection_scope
        WHERE r.run_id = ANY(requested_ids)
          AND r.status = 'completed'
          AND r.contract_version = '3.0.0'
          AND r.hash_version = 1
          AND r.metadata ->> 'load_strategy' = 'full'
          AND r.started_at <= r.finished_at
          AND r.finished_at <= statement_timestamp()
          AND r.started_at >= statement_timestamp() - interval '72 hours'
    )
    SELECT COALESCE(
        cardinality(requested_ids) = 7
        AND array_position(requested_ids, NULL::uuid) IS NULL
        AND NOT (
            '00000000-0000-0000-0000-000000000000'::uuid
            = ANY(requested_ids)
        )
        AND (SELECT count(DISTINCT id)
             FROM unnest(requested_ids) AS u(id)) = 7
        AND (SELECT count(*) FROM valid) = 7
        AND (SELECT count(DISTINCT (source_name, collection_scope))
             FROM valid) = 7,
        FALSE
    );
$function$;

ALTER FUNCTION
    matchpoint_evidence.verify_operational_runs(uuid[])
OWNER TO matchpoint_evidence_owner;

REVOKE ALL ON FUNCTION
    matchpoint_evidence.verify_operational_runs(uuid[])
FROM PUBLIC;

COMMIT;
