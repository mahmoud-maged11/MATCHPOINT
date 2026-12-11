BEGIN;

CREATE FUNCTION matchpoint_evidence.verify_operational_runs_v4(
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
            ('egyincs', 'jobs'),
            ('egyincs', 'lp_course'),
            ('nti', 'default'),
            ('devpost', 'default')
    ),
    valid AS (
        SELECT r.run_id, r.source_name, r.collection_scope,
               r.metadata ->> 'load_strategy' AS strategy
        FROM bronze.collection_runs AS r
        JOIN expected AS e
          ON e.source_name = r.source_name
         AND e.collection_scope = r.collection_scope
        WHERE r.run_id = ANY(requested_ids)
          AND r.status = 'completed'
          AND r.contract_version = '3.0.0'
          AND r.hash_version = 1
          AND (
              r.metadata ->> 'load_strategy' = 'full'
              OR (
                  r.source_name = 'egyincs'
                  AND r.metadata ->> 'load_strategy' = 'incremental'
              )
          )
          AND r.started_at <= r.finished_at
          AND r.finished_at <= statement_timestamp()
          AND r.started_at >= statement_timestamp() - interval '72 hours'
    )
    SELECT COALESCE(
        cardinality(requested_ids) = 5
        AND array_position(requested_ids, NULL::uuid) IS NULL
        AND NOT (
            '00000000-0000-0000-0000-000000000000'::uuid
            = ANY(requested_ids)
        )
        AND (SELECT count(DISTINCT id)
             FROM unnest(requested_ids) AS u(id)) = 5
        AND (SELECT count(*) FROM valid) = 5
        AND (
            (SELECT count(*) FROM valid WHERE strategy = 'full') = 5
            OR (
                (SELECT count(*) FROM valid
                 WHERE source_name = 'egyincs'
                   AND strategy = 'incremental') = 2
                AND
                (SELECT count(*) FROM valid
                 WHERE source_name <> 'egyincs'
                   AND strategy = 'full') = 3
            )
        )
        AND (SELECT count(DISTINCT (source_name, collection_scope))
             FROM valid) = 5,
        FALSE
    );
$function$;

ALTER FUNCTION
    matchpoint_evidence.verify_operational_runs_v4(uuid[])
OWNER TO matchpoint_evidence_owner;

REVOKE ALL ON FUNCTION
    matchpoint_evidence.verify_operational_runs_v4(uuid[])
    FROM PUBLIC;

GRANT EXECUTE ON FUNCTION matchpoint_evidence.verify_operational_runs_v4(uuid[]) TO matchpoint_serving, matchpoint_transformation;

COMMIT;
