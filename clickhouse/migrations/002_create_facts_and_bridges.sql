-- ============================================================================
-- MATCHPOINT ClickHouse Migration 002: Core Facts, Bridges & Staging Twins
-- Source: PostgreSQL gold.fct_* & gold.bridge_* (Contract v3.0.0, ADR-051..053)
-- ============================================================================

-- 7. fct_opportunities (Grain: 1 row per unique canonical opportunity_id)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.fct_opportunities
(
    opportunity_id                  UUID,
    primary_source_listing_id       UUID,
    primary_source_name             LowCardinality(String),
    primary_source_url              String,
    organization_key                Nullable(String),
    location_key                    Nullable(String),
    published_date_key              Nullable(Int32),
    deadline_date_key               Nullable(Int32),
    first_seen_date_key             Int32,
    last_seen_date_key              Int32,
    title                           String,
    organization                    Nullable(String),
    description                     Nullable(String),
    opportunity_type                LowCardinality(String),
    location_display                Nullable(String),
    standardized_city               Nullable(String),
    standardized_governorate        Nullable(String),
    standardized_country            Nullable(String),
    country_code                    LowCardinality(Nullable(String)),
    is_online_location_label        Bool,
    applicant_eligibility_raw         Nullable(String),
    experience_level                LowCardinality(Nullable(String)),
    experience_level_raw            Nullable(String),
    experience_years_min            Nullable(Decimal(5, 2)),
    experience_years_max            Nullable(Decimal(5, 2)),
    education_level                 Nullable(String),
    requirements                    Nullable(String),
    salary_min                      Nullable(Decimal(14, 2)),
    salary_max                      Nullable(Decimal(14, 2)),
    salary_midpoint                 Nullable(Decimal(14, 2)),
    currency                        LowCardinality(Nullable(String)),
    salary_period                   LowCardinality(Nullable(String)),
    published_at                    Nullable(DateTime64(6, 'UTC')),
    published_at_raw                Nullable(String),
    published_at_precision          LowCardinality(Nullable(String)),
    deadline                        Nullable(DateTime64(6, 'UTC')),
    deadline_raw                    Nullable(String),
    deadline_precision              LowCardinality(Nullable(String)),
    is_deadline_reliable            Bool,
    effective_status                LowCardinality(String),
    primary_effective_status        LowCardinality(String),
    primary_observed_status         LowCardinality(String),
    observed_effective_statuses     String,
    lifecycle_evaluated_at          DateTime64(6, 'UTC'),
    is_active                       Bool,
    is_expired                      Bool,
    is_closed                       Bool,
    is_unknown_status               Bool,
    has_disclosed_salary            Bool,
    is_multi_source                 Bool,
    source_count                    Int64,
    source_names                    String,
    all_source_urls                 String,
    match_methods_present           String,
    has_source_attribute_conflicts  Bool,
    conflicting_attributes          String,
    work_modes                      Nullable(String),
    employment_types                Nullable(String),
    categories                      Nullable(String),
    required_skills                 Nullable(String),
    first_seen_at                   DateTime64(6, 'UTC'),
    last_seen_at                    DateTime64(6, 'UTC'),
    latest_collected_at             DateTime64(6, 'UTC')
)
ENGINE = MergeTree()
ORDER BY (effective_status, opportunity_type, primary_source_name, coalesce(published_date_key, 0), opportunity_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_fct_opportunities
AS matchpoint_analytics.fct_opportunities;

-- 8. fct_opportunity_sources (Grain: 1 row per accepted source_listing_id)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.fct_opportunity_sources
(
    source_listing_id               UUID,
    opportunity_id                  UUID,
    source_name                     LowCardinality(String),
    source_opportunity_id           String,
    source_identity_key             String,
    source_url                      String,
    external_application_url_raw    Nullable(String),
    canonical_anchor_key            String,
    match_method                    LowCardinality(String),
    match_evidence                  String,
    is_primary_source               Bool,
    source_authority_rank           Int32,
    completeness_score              Int32,
    source_title                    String,
    source_organization             Nullable(String),
    source_opportunity_type         LowCardinality(String),
    source_location_display         Nullable(String),
    observed_status                 LowCardinality(String),
    effective_status                LowCardinality(String),
    first_seen_at                   DateTime64(6, 'UTC'),
    last_seen_at                    DateTime64(6, 'UTC'),
    content_hash                    String,
    content_version                 Int32,
    last_collection_run_id          UUID
)
ENGINE = MergeTree()
ORDER BY (source_name, match_method, opportunity_id, source_listing_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_fct_opportunity_sources
AS matchpoint_analytics.fct_opportunity_sources;

-- 9. fct_collection_runs (Grain: 1 row per collection run_id)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.fct_collection_runs
(
    run_id                              UUID,
    source_name                         LowCardinality(String),
    collection_scope                    LowCardinality(String),
    collection_mode                     LowCardinality(String),
    run_status                          LowCardinality(String),
    started_at                          DateTime64(6, 'UTC'),
    finished_at                         Nullable(DateTime64(6, 'UTC')),
    started_date_key                    Int32,
    run_duration_seconds                Nullable(Decimal(12, 2)),
    records_received                    Int32,
    records_inserted                    Int32,
    records_updated                     Int32,
    records_unchanged                   Int32,
    records_invalid                     Int32,
    records_stale                       Int32,
    records_conflicted                  Int32,
    persisted_invalid_record_count      Int64,
    persisted_vs_reported_invalid_diff  Int64,
    has_invalid_counter_anomaly         Bool,
    invalid_record_rate                 Nullable(Decimal(6, 4)),
    is_completed                        Bool,
    is_failed                           Bool,
    contract_version                    LowCardinality(String),
    hash_version                        Int32,
    error_message                       Nullable(String)
)
ENGINE = MergeTree()
ORDER BY (source_name, started_date_key, run_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_fct_collection_runs
AS matchpoint_analytics.fct_collection_runs;

-- 10. bridge_opportunity_skills (Grain: 1 row per opportunity_id, skill_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.bridge_opportunity_skills
(
    opportunity_skill_id    String,
    opportunity_id          UUID,
    skill_key               String,
    skill_name              String,
    skill_group             LowCardinality(Nullable(String)),
    is_alias_mapped         Bool,
    skill_source_type       LowCardinality(String),
    is_candidate_skill      Bool,
    supporting_source_count Int64
)
ENGINE = MergeTree()
ORDER BY (skill_key, opportunity_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_bridge_opportunity_skills
AS matchpoint_analytics.bridge_opportunity_skills;

-- 11. bridge_opportunity_categories (Grain: 1 row per opportunity_id, category_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.bridge_opportunity_categories
(
    opportunity_category_id String,
    opportunity_id          UUID,
    category_key            String,
    category_name           String,
    supporting_source_count Int64
)
ENGINE = MergeTree()
ORDER BY (category_key, opportunity_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_bridge_opportunity_categories
AS matchpoint_analytics.bridge_opportunity_categories;

-- 12. bridge_opportunity_work_modes (Grain: 1 row per opportunity_id, work_mode)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.bridge_opportunity_work_modes
(
    opportunity_work_mode_id    String,
    opportunity_id              UUID,
    work_mode                   LowCardinality(String)
)
ENGINE = MergeTree()
ORDER BY (work_mode, opportunity_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_bridge_opportunity_work_modes
AS matchpoint_analytics.bridge_opportunity_work_modes;

-- 13. bridge_opportunity_employment_types (Grain: 1 row per opportunity_id, employment_type)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.bridge_opportunity_employment_types
(
    opportunity_employment_type_id  String,
    opportunity_id                  UUID,
    employment_type                 LowCardinality(String)
)
ENGINE = MergeTree()
ORDER BY (employment_type, opportunity_id);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_bridge_opportunity_employment_types
AS matchpoint_analytics.bridge_opportunity_employment_types;
