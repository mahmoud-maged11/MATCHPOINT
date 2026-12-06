WITH expected_sources(source_name) AS (
    VALUES
        ('wuzzuf'), ('forasna'), ('egyincs'),
        ('itida'), ('nti'), ('devpost')
),
actual_sources AS (
    SELECT source_name
    FROM {{ ref('supported_sources') }}
    WHERE is_active_collection
       OR is_current_opportunity_eligible
),
expected_units(source_name, collection_scope) AS (
    VALUES
        ('wuzzuf', 'default'),
        ('forasna', 'default'),
        ('egyincs', 'jobs'),
        ('egyincs', 'lp_course'),
        ('itida', 'default'),
        ('nti', 'default'),
        ('devpost', 'default')
),
actual_units AS (
    SELECT source_name, collection_scope
    FROM {{ ref('active_collection_units') }}
),
source_errors AS (
    (SELECT * FROM expected_sources EXCEPT SELECT * FROM actual_sources)
    UNION ALL
    (SELECT * FROM actual_sources EXCEPT SELECT * FROM expected_sources)
),
unit_errors AS (
    (SELECT * FROM expected_units EXCEPT SELECT * FROM actual_units)
    UNION ALL
    (SELECT * FROM actual_units EXCEPT SELECT * FROM expected_units)
)
SELECT 'active source set mismatch' AS failure_reason, source_name, NULL::TEXT AS collection_scope
FROM source_errors
UNION ALL
SELECT 'active collection unit set mismatch', source_name, collection_scope
FROM unit_errors
UNION ALL
SELECT 'active source eligibility flags disagree', source_name, NULL::TEXT
FROM {{ ref('supported_sources') }}
WHERE is_active_collection IS DISTINCT FROM is_current_opportunity_eligible
UNION ALL
SELECT 'source dimension unit count mismatch', sources.source_name, NULL::TEXT
FROM {{ ref('dim_sources') }} sources
LEFT JOIN (
    SELECT source_name, COUNT(*) AS unit_count
    FROM {{ ref('active_collection_units') }}
    GROUP BY source_name
) units USING (source_name)
WHERE sources.active_collection_unit_count <> COALESCE(units.unit_count, 0)
UNION ALL
SELECT 'duplicate active collection unit', source_name, collection_scope
FROM {{ ref('active_collection_units') }}
GROUP BY source_name, collection_scope
HAVING COUNT(*) <> 1
