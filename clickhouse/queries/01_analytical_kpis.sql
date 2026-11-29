-- ============================================================================
-- MATCHPOINT ClickHouse Analytical KPIs (Contract v3.0.0, ADR-006..054)
-- Enforces strict anti-double-counting & additivity rules
-- ============================================================================

-- KPI 1: Executive Canonical Overview (Strictly 1 row per canonical opportunity)
SELECT
    count()                                                     AS total_canonical_opportunities,
    countIf(is_active)                                          AS active_opportunities,
    countIf(is_expired)                                         AS expired_opportunities,
    countIf(is_closed)                                          AS closed_opportunities,
    countIf(is_unknown_status)                                  AS unknown_status_opportunities,
    countIf(is_multi_source)                                    AS multi_source_opportunities,
    round(countIf(is_multi_source) / nullIf(count(), 0), 4)     AS overlap_rate,
    countIf(has_disclosed_salary)                               AS disclosed_salary_opportunities,
    round(countIf(has_disclosed_salary) / nullIf(count(), 0), 4) AS salary_disclosure_rate
FROM matchpoint_analytics.fct_opportunities;

-- KPI 2: Opportunity Type & Lifecycle Status Matrix (Strictly Additive)
SELECT
    opportunity_type,
    effective_status,
    count()                                     AS canonical_opportunities,
    countIf(is_multi_source)                    AS multi_source_opportunities,
    countIf(has_disclosed_salary)               AS disclosed_salary_opportunities
FROM matchpoint_analytics.fct_opportunities
GROUP BY opportunity_type, effective_status
ORDER BY opportunity_type, canonical_opportunities DESC;

-- KPI 3: Source Attribution vs Platform Reach (Anti-Double-Counting Guardrail)
-- Note: primary_canonical_opportunities is additive; canonical_opportunities_contributed is non-additive
SELECT
    source_name,
    source_display_name,
    source_authority_rank,
    total_source_listings,
    primary_canonical_opportunities,
    canonical_opportunities_contributed,
    round(primary_canonical_opportunities / nullIf(sum(primary_canonical_opportunities) OVER (), 0), 4) AS primary_share_pct,
    primary_active_opportunities,
    active_contributed_opportunities
FROM matchpoint_analytics.mart_opportunities_by_source
ORDER BY source_authority_rank ASC;

-- KPI 4: Top 20 Candidate Skills Demand (ADR-007: Candidate Skills)
SELECT
    skill_key,
    skill_name,
    coalesce(skill_group, 'Uncategorized') AS skill_group,
    canonical_opportunity_count,
    active_opportunity_count,
    share_of_opportunities_with_skills
FROM matchpoint_analytics.mart_skill_demand
ORDER BY canonical_opportunity_count DESC, skill_name ASC
LIMIT 20;

-- KPI 5: Top Categories Demand (Non-additive across categories)
SELECT
    category_key,
    category_name,
    canonical_opportunity_count,
    active_opportunity_count,
    disclosed_salary_opportunity_count
FROM matchpoint_analytics.mart_opportunities_by_category
ORDER BY canonical_opportunity_count DESC
LIMIT 20;

-- KPI 6: Geographic & Egyptian Governorate Distribution (Strictly Additive incl. Unreported)
SELECT
    coalesce(country_code, 'UNR')           AS country_code,
    coalesce(standardized_country, 'Unreported') AS country,
    coalesce(standardized_governorate, location_display) AS governorate_or_label,
    is_online_location_label,
    is_unreported_location,
    sum(canonical_opportunity_count)        AS canonical_opportunities,
    sum(active_opportunity_count)           AS active_opportunities
FROM matchpoint_analytics.mart_opportunities_by_location
GROUP BY country_code, country, governorate_or_label, is_online_location_label, is_unreported_location
ORDER BY canonical_opportunities DESC
LIMIT 25;

-- KPI 7A: Work Mode Breakdown by Opportunity Type (Do NOT cross-sum with Employment Type)
SELECT
    opportunity_type,
    work_mode,
    opportunities_with_work_mode_count,
    active_opportunities_count,
    disclosed_salary_opportunities_count
FROM matchpoint_analytics.mart_opportunities_by_work_mode
ORDER BY opportunity_type, opportunities_with_work_mode_count DESC;

-- KPI 7B: Employment Type Breakdown by Opportunity Type (Do NOT cross-sum with Work Mode)
SELECT
    opportunity_type,
    employment_type,
    opportunities_with_employment_type_count,
    active_opportunities_count,
    disclosed_salary_opportunities_count
FROM matchpoint_analytics.mart_opportunities_by_employment_type
ORDER BY opportunity_type, opportunities_with_employment_type_count DESC;

-- KPI 8: Disclosed Salary Distribution by Currency & Period (Never mix currencies/periods)
SELECT
    opportunity_type,
    currency,
    salary_period,
    count()                                         AS disclosed_count,
    round(min(salary_min), 2)                       AS min_salary,
    round(quantile(0.5)(salary_midpoint), 2)        AS median_salary_midpoint,
    round(avg(salary_midpoint), 2)                  AS avg_salary_midpoint,
    round(max(salary_max), 2)                       AS max_salary
FROM matchpoint_analytics.fct_opportunities
WHERE has_disclosed_salary = true
  AND currency IS NOT NULL
  AND salary_period IS NOT NULL
GROUP BY opportunity_type, currency, salary_period
ORDER BY disclosed_count DESC;

-- KPI 9: Reliable Publication Trend (Excludes missing/relative dates per ADR-006)
SELECT
    toStartOfMonth(published_date)          AS published_month_start,
    opportunity_type,
    sum(canonical_opportunity_count)        AS published_opportunities,
    sum(multi_source_opportunity_count)     AS multi_source_opportunities,
    sum(disclosed_salary_opportunity_count) AS disclosed_salary_opportunities
FROM matchpoint_analytics.mart_opportunity_lifecycle_trends
GROUP BY published_month_start, opportunity_type
ORDER BY published_month_start DESC, published_opportunities DESC;

-- KPI 10: Collection Pipeline Health & Scraper Reliability Telemetry
SELECT
    source_name,
    count()                                             AS total_runs,
    countIf(is_completed)                               AS completed_runs,
    countIf(is_failed)                                  AS failed_runs,
    sum(records_received)                               AS total_received,
    sum(records_inserted)                               AS total_inserted,
    sum(records_updated)                                AS total_updated,
    sum(persisted_invalid_record_count)                 AS total_invalid_persisted,
    countIf(has_invalid_counter_anomaly)                AS runs_with_counter_anomaly,
    round(avg(run_duration_seconds), 2)                 AS avg_duration_sec,
    max(started_at)                                     AS last_run_started_utc
FROM matchpoint_analytics.fct_collection_runs
GROUP BY source_name
ORDER BY total_received DESC;
