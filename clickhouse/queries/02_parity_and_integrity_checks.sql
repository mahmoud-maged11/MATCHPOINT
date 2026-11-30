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

-- CHECK 5: JSON Array NULL vs '[]' Contract Preservation (ADR-011)
SELECT
    countIf(work_modes IS NULL)     AS null_work_modes,
    countIf(work_modes = '[]')      AS empty_array_work_modes,
    countIf(required_skills IS NULL) AS null_skills,
    countIf(required_skills = '[]')  AS empty_array_skills
FROM matchpoint_analytics.fct_opportunities;
