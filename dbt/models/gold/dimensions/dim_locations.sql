{{
    config(
        indexes=[
            {'columns': ['location_key'], 'unique': True},
            {'columns': ['has_canonical_opportunities']}
        ]
    )
}}

-- Conformed opportunity location dimension (strictly opportunity location; separate from
-- organization headquarters, work_modes, and applicant geographic eligibility).
-- Secondary-only source locations are retained with canonical_opportunity_count = 0 and
-- has_canonical_opportunities = FALSE so downstream consumers can filter reliably.

WITH canonical_stats AS (
    SELECT
        location_key,
        COUNT(*) AS canonical_opportunity_count,
        COUNT(*) FILTER (WHERE is_analytics_eligible) AS analytics_canonical_opportunity_count,
        COUNT(*) FILTER (WHERE is_active AND is_operationally_eligible) AS active_opportunity_count
    FROM {{ ref('fct_opportunities') }}
    WHERE location_key IS NOT NULL
    GROUP BY location_key
),

analytics_listing_stats AS (
    SELECT sl.location_key AS location_key,
        COUNT(DISTINCT sl.source_listing_id) AS analytics_source_listing_count
    FROM {{ ref('silver_source_listings') }} sl
    JOIN {{ ref('supported_sources') }} policy
      ON policy.source_name = sl.source_name
    WHERE policy.is_analytics_eligible
      AND sl.location_key IS NOT NULL
    GROUP BY sl.location_key
)

SELECT
    l.location_key,
    l.location_display,
    l.standardized_city,
    l.standardized_governorate,
    l.standardized_country,
    l.country_code,
    l.is_online_location_label,
    l.is_standardized_mapping,
    l.observed_raw_locations,
    l.source_listing_count,
    COALESCE(als.analytics_source_listing_count, 0) AS analytics_source_listing_count,
    COALESCE(cs.analytics_canonical_opportunity_count, 0) AS analytics_canonical_opportunity_count,
    COALESCE(cs.canonical_opportunity_count, 0) AS canonical_opportunity_count,
    COALESCE(cs.active_opportunity_count, 0) AS active_opportunity_count,
    (COALESCE(cs.canonical_opportunity_count, 0) > 0) AS has_canonical_opportunities

FROM {{ ref('silver_locations') }} l
LEFT JOIN canonical_stats cs
    ON l.location_key = cs.location_key
LEFT JOIN analytics_listing_stats als
    ON l.location_key = als.location_key
