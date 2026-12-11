\set ON_ERROR_STOP on
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

DO $target$
BEGIN
    IF current_database() <> 'mp_airflow_v3_7026f6f50775' THEN
        RAISE EXCEPTION 'UNEXPECTED_ACCEPTANCE_DATABASE';
    END IF;
END;
$target$;

SELECT 'source_listings=' || count(*) FROM bronze.source_listings;

WITH expected(source_name, collection_scope) AS (
    VALUES ('wuzzuf', 'default'), ('egyincs', 'jobs'), ('egyincs', 'lp_course'),
           ('itida', 'default'), ('nti', 'default'), ('devpost', 'default')
),
classified AS (
    SELECT e.source_name, e.collection_scope, r.run_id,
           r.metadata ->> 'load_strategy' AS strategy,
           r.status = 'completed' AND r.contract_version = '3.0.0'
               AND r.hash_version = 1 AND r.started_at <= r.finished_at
               AND r.finished_at <= statement_timestamp() AS compatible,
           r.started_at >= statement_timestamp() - interval '72 hours' AS fresh
    FROM expected AS e
    LEFT JOIN bronze.collection_runs AS r
      ON (r.source_name, r.collection_scope) = (e.source_name, e.collection_scope)
)
SELECT source_name || '.' || collection_scope
    || '|persisted=' || count(run_id)
    || '|eligible_history_full=' || count(*) FILTER (WHERE compatible AND strategy = 'full')
    || '|eligible_history_incremental=' || count(*) FILTER (WHERE compatible AND source_name = 'egyincs' AND strategy = 'incremental')
    || '|fresh_full=' || count(*) FILTER (WHERE compatible AND fresh AND strategy = 'full')
    || '|fresh_incremental=' || count(*) FILTER (WHERE compatible AND fresh AND source_name = 'egyincs' AND strategy = 'incremental')
FROM classified
GROUP BY source_name, collection_scope
ORDER BY source_name, collection_scope;

ROLLBACK;
