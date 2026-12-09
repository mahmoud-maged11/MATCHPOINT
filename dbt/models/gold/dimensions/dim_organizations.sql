{{
    config(
        indexes=[
            {'columns': ['organization_key'], 'unique': True},
            {'columns': ['has_canonical_opportunities']}
        ]
    )
}}

WITH canonical_stats AS (
    SELECT
        organization_key,
        COUNT(*) AS canonical_opportunity_count,
        COUNT(*) FILTER (WHERE is_analytics_eligible) AS analytics_canonical_opportunity_count,
        COUNT(*) FILTER (WHERE is_active AND is_operationally_eligible) AS active_opportunity_count
    FROM {{ ref('fct_opportunities') }}
    WHERE organization_key IS NOT NULL
    GROUP BY organization_key
),

analytics_listing_stats AS (
    SELECT sl.organization_key AS organization_key,
        COUNT(DISTINCT sl.source_listing_id) AS analytics_source_listing_count
    FROM {{ ref('silver_source_listings') }} sl
    JOIN {{ ref('supported_sources') }} policy
      ON policy.source_name = sl.source_name
    WHERE policy.is_analytics_eligible
      AND sl.organization_key IS NOT NULL
    GROUP BY sl.organization_key
)

SELECT
    o.organization_key,
    o.organization_name,
    o.is_alias_mapped,
    o.observed_raw_names,
    o.source_listing_count,
    COALESCE(als.analytics_source_listing_count, 0) AS analytics_source_listing_count,
    COALESCE(cs.analytics_canonical_opportunity_count, 0) AS analytics_canonical_opportunity_count,
    COALESCE(cs.canonical_opportunity_count, 0) AS canonical_opportunity_count,
    COALESCE(cs.active_opportunity_count, 0) AS active_opportunity_count,
    (COALESCE(cs.canonical_opportunity_count, 0) > 0) AS has_canonical_opportunities

FROM {{ ref('silver_organizations') }} o
LEFT JOIN canonical_stats cs
    ON o.organization_key = cs.organization_key
LEFT JOIN analytics_listing_stats als
    ON o.organization_key = als.organization_key
