SELECT opportunities.opportunity_id
FROM {{ ref('fct_opportunities') }} opportunities
WHERE opportunities.is_operationally_eligible IS DISTINCT FROM EXISTS (
    SELECT 1
    FROM {{ ref('silver_opportunity_sources') }} opportunity_sources
    INNER JOIN {{ ref('supported_sources') }} source_policy
        ON source_policy.source_name = opportunity_sources.source_name
    WHERE opportunity_sources.opportunity_id = opportunities.opportunity_id
      AND source_policy.is_current_opportunity_eligible
)
