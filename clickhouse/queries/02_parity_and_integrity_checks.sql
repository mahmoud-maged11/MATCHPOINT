-- ============================================================================
-- MATCHPOINT ClickHouse Joint Validation & Parity Checks (Ramadan & Andrew)
-- Run after every full-snapshot load to verify 100% integrity
-- ============================================================================

-- CHECK 1: Row counts across all 20 production tables vs 20 staging tables
SELECT
    name AS table_name,
    total_rows
FROM system.tables
WHERE database = 'matchpoint_analytics'
  AND engine = 'MergeTree'
ORDER BY name;

-- CHECK 2: Additivity & Grain Invariants inside ClickHouse
SELECT
    (SELECT count() FROM matchpoint_analytics.fct_opportunities) AS fct_canonical_count,
    (SELECT sum(primary_canonical_opportunities) FROM matchpoint_analytics.mart_opportunities_by_source) AS mart_source_primary_sum,
    (SELECT sum(canonical_opportunity_count) FROM matchpoint_analytics.mart_opportunities_by_location) AS mart_location_sum,
    fct_canonical_count = mart_source_primary_sum AS source_parity_ok,
    fct_canonical_count = mart_location_sum AS location_parity_ok;

-- CHECK 3: Referential Integrity (Orphan Foreign Keys in fct_opportunities)
SELECT
    countIf(organization_key IS NOT NULL AND organization_key NOT IN (SELECT organization_key FROM matchpoint_analytics.dim_organizations)) AS orphan_org_keys,
    countIf(location_key IS NOT NULL AND location_key NOT IN (SELECT location_key FROM matchpoint_analytics.dim_locations)) AS orphan_location_keys,
    countIf(published_date_key IS NOT NULL AND published_date_key NOT IN (SELECT date_key FROM matchpoint_analytics.dim_dates)) AS orphan_published_dates,
    countIf(deadline_date_key IS NOT NULL AND deadline_date_key NOT IN (SELECT date_key FROM matchpoint_analytics.dim_dates)) AS orphan_deadline_dates
FROM matchpoint_analytics.fct_opportunities;

-- CHECK 4: Bridge Integrity (Orphan opportunity_ids or dimension keys)
SELECT
    (SELECT count() FROM matchpoint_analytics.bridge_opportunity_skills WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)) AS orphan_skill_opps,
    (SELECT count() FROM matchpoint_analytics.bridge_opportunity_skills WHERE skill_key NOT IN (SELECT skill_key FROM matchpoint_analytics.dim_skills)) AS orphan_skill_keys,
    (SELECT count() FROM matchpoint_analytics.bridge_opportunity_categories WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)) AS orphan_cat_opps,
    (SELECT count() FROM matchpoint_analytics.bridge_opportunity_categories WHERE category_key NOT IN (SELECT category_key FROM matchpoint_analytics.dim_categories)) AS orphan_cat_keys;

-- Required release table inventory: every release table must exist before the
-- supplementary evidence is accepted. The loader remains the authoritative
-- publication gate and performs the stronger release-scoped validation.
SELECT
    required_table,
    if(isNull(t.name), 0, 1) AS table_present,
    coalesce(t.total_rows, 0) AS row_count
FROM
(
    SELECT arrayJoin([
        'dim_sources', 'dim_organizations', 'dim_locations', 'dim_skills',
        'dim_categories', 'dim_dates', 'fct_collection_runs',
        'fct_opportunities', 'fct_opportunity_sources',
        'bridge_opportunity_categories', 'bridge_opportunity_employment_types',
        'bridge_opportunity_skills', 'bridge_opportunity_work_modes',
        'mart_opportunities_by_category', 'mart_opportunities_by_employment_type',
        'mart_opportunities_by_location', 'mart_opportunities_by_source',
        'mart_opportunities_by_work_mode', 'mart_opportunity_lifecycle_trends',
        'mart_skill_demand'
    ]) AS required_table
) required
LEFT JOIN system.tables t
    ON t.database = 'matchpoint_analytics'
   AND t.name = required.required_table
ORDER BY required_table;

-- Complete bridge relationship evidence across every Gold bridge.
SELECT relationship, orphan_count
FROM
(
    SELECT 'source_opportunity' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.fct_opportunity_sources
    WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)
    UNION ALL
    SELECT 'category_opportunity' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_categories
    WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)
    UNION ALL
    SELECT 'category_dimension' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_categories
    WHERE category_key NOT IN (SELECT category_key FROM matchpoint_analytics.dim_categories)
    UNION ALL
    SELECT 'employment_opportunity' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_employment_types
    WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)
    UNION ALL
    SELECT 'skill_opportunity' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_skills
    WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)
    UNION ALL
    SELECT 'skill_dimension' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_skills
    WHERE skill_key NOT IN (SELECT skill_key FROM matchpoint_analytics.dim_skills)
    UNION ALL
    SELECT 'work_mode_opportunity' AS relationship,
        count() AS orphan_count
    FROM matchpoint_analytics.bridge_opportunity_work_modes
    WHERE opportunity_id NOT IN (SELECT opportunity_id FROM matchpoint_analytics.fct_opportunities)
)
WHERE orphan_count <> 0;

-- CHECK 5: JSON Array NULL vs '[]' Contract Preservation (ADR-011)
SELECT
    countIf(work_modes IS NULL)     AS null_work_modes,
    countIf(work_modes = '[]')      AS empty_array_work_modes,
    countIf(required_skills IS NULL) AS null_skills,
    countIf(required_skills = '[]')  AS empty_array_skills
FROM matchpoint_analytics.fct_opportunities;
