{{
    config(
        indexes=[
            {'columns': ['skill_key'], 'unique': True}
        ]
    )
}}

WITH canonical_stats AS (
    SELECT
        bs.skill_key,
        COUNT(DISTINCT bs.opportunity_id) AS canonical_opportunity_count,
        COUNT(DISTINCT bs.opportunity_id) FILTER (WHERE o.is_analytics_eligible) AS analytics_canonical_opportunity_count,
        COUNT(DISTINCT bs.opportunity_id) FILTER (WHERE o.is_active AND o.is_operationally_eligible) AS active_opportunity_count
    FROM {{ ref('bridge_opportunity_skills') }} bs
    INNER JOIN {{ ref('fct_opportunities') }} o
        ON bs.opportunity_id = o.opportunity_id
    GROUP BY bs.skill_key
),

analytics_listing_stats AS (
    SELECT x.skill_key AS skill_key,
        COUNT(DISTINCT sl.source_listing_id) AS analytics_source_listing_count
    FROM {{ ref('int_listing_skills_normalized') }} x
    JOIN {{ ref('silver_source_listings') }} sl
      ON sl.source_listing_id = x.source_listing_id
    JOIN {{ ref('supported_sources') }} policy
      ON policy.source_name = sl.source_name
    WHERE policy.is_analytics_eligible
      AND x.skill_key IS NOT NULL
    GROUP BY x.skill_key
)

SELECT
    s.skill_key,
    s.skill_name,
    s.skill_group,
    s.is_alias_mapped,
    s.is_candidate_skill,
    s.observed_raw_skills,
    s.source_listing_count,
    COALESCE(als.analytics_source_listing_count, 0) AS analytics_source_listing_count,
    COALESCE(cs.analytics_canonical_opportunity_count, 0) AS analytics_canonical_opportunity_count,
    COALESCE(cs.canonical_opportunity_count, 0) AS canonical_opportunity_count,
    COALESCE(cs.active_opportunity_count, 0) AS active_opportunity_count

FROM {{ ref('silver_skills') }} s
LEFT JOIN canonical_stats cs
    ON s.skill_key = cs.skill_key
LEFT JOIN analytics_listing_stats als
    ON s.skill_key = als.skill_key
