-- ============================================================================
-- MATCHPOINT ClickHouse Migration 003: Pre-Aggregated Marts & Staging Twins
-- Source: PostgreSQL gold.mart_* (Contract v3.0.0, ADR-051..053)
-- ============================================================================

-- 14. mart_opportunities_by_source (Grain: 1 row per source_name, 8 rows)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunities_by_source
(
    source_name                         LowCardinality(String),
    source_display_name                 String,
    source_authority_rank               Int32,
    collection_approach                 LowCardinality(String),
    total_source_listings               Int64,
    canonical_opportunities_contributed Int64,
    primary_canonical_opportunities     Int64,
    multi_source_listings               Int64,
    primary_active_opportunities        Int64,
    primary_expired_opportunities       Int64,
    primary_closed_opportunities        Int64,
    primary_unknown_opportunities       Int64,
    active_contributed_opportunities    Int64,
    expired_contributed_opportunities   Int64,
    closed_contributed_opportunities    Int64,
    unknown_contributed_opportunities   Int64,
    total_runs                          Int64,
    completed_runs                      Int64,
    failed_runs                         Int64,
    total_records_received              Int64,
    total_records_invalid_reported      Int64,
    total_invalid_records_persisted     Int64,
    latest_run_started_at               Nullable(DateTime64(6, 'UTC')),
    latest_seen_at                      Nullable(DateTime64(6, 'UTC'))
)
ENGINE = MergeTree()
ORDER BY (source_authority_rank, source_name);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunities_by_source
AS matchpoint_analytics.mart_opportunities_by_source;

-- 15. mart_opportunities_by_category (Grain: 1 row per active category_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunities_by_category
(
    category_key                        String,
    category_name                       String,
    canonical_opportunity_count         Int64,
    active_opportunity_count            Int64,
    expired_opportunity_count           Int64,
    closed_opportunity_count            Int64,
    unknown_opportunity_count           Int64,
    disclosed_salary_opportunity_count  Int64
)
ENGINE = MergeTree()
ORDER BY (category_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunities_by_category
AS matchpoint_analytics.mart_opportunities_by_category;

-- 16. mart_opportunities_by_location (Grain: 1 row per location_key + 'unreported')
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunities_by_location
(
    location_key                        String,
    location_display                    String,
    standardized_city                   Nullable(String),
    standardized_governorate            Nullable(String),
    standardized_country                Nullable(String),
    country_code                        LowCardinality(Nullable(String)),
    is_online_location_label            Bool,
    is_standardized_mapping             Bool,
    is_unreported_location              Bool,
    canonical_opportunity_count         Int64,
    active_opportunity_count            Int64,
    expired_opportunity_count           Int64,
    closed_opportunity_count            Int64,
    unknown_opportunity_count           Int64,
    disclosed_salary_opportunity_count  Int64
)
ENGINE = MergeTree()
ORDER BY (is_unreported_location, coalesce(country_code, ''), location_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunities_by_location
AS matchpoint_analytics.mart_opportunities_by_location;

-- 17. mart_opportunities_by_work_mode (Grain: 1 row per opportunity_type, work_mode)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunities_by_work_mode
(
    work_mode_bucket_key                String,
    opportunity_type                    LowCardinality(String),
    work_mode                           LowCardinality(String),
    opportunities_with_work_mode_count  Int64,
    active_opportunities_count          Int64,
    expired_opportunities_count         Int64,
    closed_opportunities_count          Int64,
    unknown_opportunities_count         Int64,
    disclosed_salary_opportunities_count Int64
)
ENGINE = MergeTree()
ORDER BY (opportunity_type, work_mode);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunities_by_work_mode
AS matchpoint_analytics.mart_opportunities_by_work_mode;

-- 18. mart_opportunities_by_employment_type (Grain: 1 row per opportunity_type, employment_type)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunities_by_employment_type
(
    employment_type_bucket_key              String,
    opportunity_type                        LowCardinality(String),
    employment_type                         LowCardinality(String),
    opportunities_with_employment_type_count Int64,
    active_opportunities_count              Int64,
    expired_opportunities_count             Int64,
    closed_opportunities_count              Int64,
    unknown_opportunities_count             Int64,
    disclosed_salary_opportunities_count    Int64
)
ENGINE = MergeTree()
ORDER BY (opportunity_type, employment_type);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunities_by_employment_type
AS matchpoint_analytics.mart_opportunities_by_employment_type;

-- 19. mart_skill_demand (Grain: 1 row per active candidate skill_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_skill_demand
(
    skill_key                           String,
    skill_name                          String,
    skill_group                         LowCardinality(Nullable(String)),
    is_alias_mapped                     Bool,
    is_candidate_skill                  Bool,
    canonical_opportunity_count         Int64,
    active_opportunity_count            Int64,
    expired_opportunity_count           Int64,
    closed_opportunity_count            Int64,
    unknown_opportunity_count           Int64,
    share_of_opportunities_with_skills  Nullable(Decimal(6, 4))
)
ENGINE = MergeTree()
ORDER BY (coalesce(skill_group, ''), skill_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_skill_demand
AS matchpoint_analytics.mart_skill_demand;

-- 20. mart_opportunity_lifecycle_trends (Grain: 1 row per published_date_key, opportunity_type, effective_status)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.mart_opportunity_lifecycle_trends
(
    trend_bucket_key                    String,
    published_date_key                  Int32,
    published_date                      Date32,
    published_year                      Int32,
    published_month                     Int32,
    opportunity_type                    LowCardinality(String),
    effective_status                    LowCardinality(String),
    canonical_opportunity_count         Int64,
    multi_source_opportunity_count      Int64,
    disclosed_salary_opportunity_count  Int64
)
ENGINE = MergeTree()
ORDER BY (published_date_key, opportunity_type, effective_status);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_mart_opportunity_lifecycle_trends
AS matchpoint_analytics.mart_opportunity_lifecycle_trends;
