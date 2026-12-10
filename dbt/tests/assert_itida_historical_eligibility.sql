-- Temporary collection pause must never erase historical analytical eligibility.
SELECT source_name
FROM {{ ref('supported_sources') }}
WHERE source_name = 'itida'
  AND (is_active_collection OR NOT is_analytics_eligible OR NOT is_current_opportunity_eligible)
UNION ALL
SELECT d.source_name
FROM {{ ref('dim_sources') }} d
WHERE d.source_name = 'itida'
  AND (d.is_active_collection OR d.active_collection_unit_count <> 0
       OR NOT d.is_analytics_eligible OR NOT d.is_current_opportunity_eligible)
