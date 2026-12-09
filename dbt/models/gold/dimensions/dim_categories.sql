{{
    config(
        indexes=[
            {'columns': ['category_key'], 'unique': True}
        ]
    )
}}

WITH canonical_stats AS (
    SELECT
        bc.category_key,
        COUNT(DISTINCT bc.opportunity_id) AS canonical_opportunity_count,
        COUNT(DISTINCT bc.opportunity_id) FILTER (WHERE o.is_analytics_eligible) AS analytics_canonical_opportunity_count,
        COUNT(DISTINCT bc.opportunity_id) FILTER (WHERE o.is_active AND o.is_operationally_eligible) AS active_opportunity_count
    FROM {{ ref('bridge_opportunity_categories') }} bc
    INNER JOIN {{ ref('fct_opportunities') }} o
        ON bc.opportunity_id = o.opportunity_id
    GROUP BY bc.category_key
),

analytics_listing_stats AS (
    SELECT x.category_key AS category_key,
        COUNT(DISTINCT sl.source_listing_id) AS analytics_source_listing_count
    FROM {{ ref('int_listing_categories_normalized') }} x
    JOIN {{ ref('silver_source_listings') }} sl
      ON sl.source_listing_id = x.source_listing_id
    JOIN {{ ref('supported_sources') }} policy
      ON policy.source_name = sl.source_name
    WHERE policy.is_analytics_eligible
      AND x.category_key IS NOT NULL
    GROUP BY x.category_key
)

SELECT
    c.category_key,
    c.category_name,
    c.observed_raw_categories,
    c.source_listing_count,
    COALESCE(als.analytics_source_listing_count, 0) AS analytics_source_listing_count,
    COALESCE(cs.analytics_canonical_opportunity_count, 0) AS analytics_canonical_opportunity_count,
    COALESCE(cs.canonical_opportunity_count, 0) AS canonical_opportunity_count,
    COALESCE(cs.active_opportunity_count, 0) AS active_opportunity_count

FROM {{ ref('silver_categories') }} c
LEFT JOIN canonical_stats cs
    ON c.category_key = cs.category_key
LEFT JOIN analytics_listing_stats als
    ON c.category_key = als.category_key
