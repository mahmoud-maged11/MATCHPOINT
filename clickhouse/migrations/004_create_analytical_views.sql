-- ============================================================================
-- MATCHPOINT ClickHouse Migration 004: Analytical Serving Views (ADR-054)
-- Enforces semantic guardrails for Power BI & BI consumers
-- ============================================================================

-- 1. Standard Calendar Range Date Dimension (excludes 1970-01-01 / 9999-12-31 outliers, ADR-006)
CREATE OR REPLACE VIEW matchpoint_analytics.vw_dim_dates_standard AS
SELECT *
FROM matchpoint_analytics.dim_dates
WHERE is_within_standard_calendar_range = true;

-- 2. Active Canonical Organizations Slicer View (excludes secondary-only orgs with 0 canonical rows)
CREATE OR REPLACE VIEW matchpoint_analytics.vw_dim_organizations_active AS
SELECT *
FROM matchpoint_analytics.dim_organizations
WHERE has_canonical_opportunities = true;

-- 3. Active Canonical Locations Slicer View (excludes secondary-only locations with 0 canonical rows)
CREATE OR REPLACE VIEW matchpoint_analytics.vw_dim_locations_active AS
SELECT *
FROM matchpoint_analytics.dim_locations
WHERE has_canonical_opportunities = true;

-- 4. Executive KPI Summary View (Strict anti-double-counting canonical metrics)
CREATE OR REPLACE VIEW matchpoint_analytics.vw_kpi_executive_summary AS
SELECT
    count()                                         AS total_canonical_opportunities,
    countIf(is_active)                              AS active_opportunities,
    countIf(is_expired)                             AS expired_opportunities,
    countIf(is_closed)                              AS closed_opportunities,
    countIf(is_unknown_status)                      AS unknown_status_opportunities,
    countIf(is_multi_source)                        AS multi_source_opportunities,
    round(countIf(is_multi_source) / nullIf(count(), 0), 4) AS deduplication_overlap_rate,
    countIf(has_disclosed_salary)                   AS disclosed_salary_opportunities,
    round(countIf(has_disclosed_salary) / nullIf(count(), 0), 4) AS salary_disclosure_rate,
    sum(source_count)                               AS total_accepted_source_listings,
    max(latest_collected_at)                        AS latest_collection_timestamp_utc
FROM matchpoint_analytics.fct_opportunities;
