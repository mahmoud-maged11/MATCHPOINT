SELECT opportunities.opportunity_id
FROM {{ ref('fct_opportunities') }} opportunities
WHERE opportunities.is_analytics_eligible IS DISTINCT FROM EXISTS (
    SELECT 1
    FROM {{ ref('silver_opportunity_sources') }} mappings
    JOIN {{ ref('supported_sources') }} policy
      ON policy.source_name = mappings.source_name
    WHERE mappings.opportunity_id = opportunities.opportunity_id
      AND policy.is_analytics_eligible
)
OR (
    opportunities.is_operationally_eligible
    AND NOT opportunities.is_analytics_eligible
)
