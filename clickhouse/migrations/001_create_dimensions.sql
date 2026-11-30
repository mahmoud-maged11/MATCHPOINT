-- ============================================================================
-- MATCHPOINT ClickHouse Migration 001: Conformed Dimensions & Staging Twins
-- Source: PostgreSQL gold.dim_* (Data Contract v3.0.0, ADR-051..053)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS matchpoint_analytics;

-- 1. dim_sources (Grain: 1 row per approved source_name, 8 rows)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_sources
(
    source_name                   LowCardinality(String),
    source_display_name           String,
    source_authority_rank         Int32,
    collection_approach           LowCardinality(String),
    source_listing_count          Int64,
    canonical_participating_count Int64,
    canonical_primary_count       Int64,
    total_collection_runs         Int64,
    completed_collection_runs     Int64,
    earliest_seen_at              Nullable(DateTime64(6, 'UTC')),
    latest_seen_at                Nullable(DateTime64(6, 'UTC')),
    latest_run_started_at         Nullable(DateTime64(6, 'UTC'))
)
ENGINE = MergeTree()
ORDER BY (source_authority_rank, source_name);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_sources
AS matchpoint_analytics.dim_sources;

-- 2. dim_organizations (Grain: 1 row per standardized organization_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_organizations
(
    organization_key            String,
    organization_name           String,
    is_alias_mapped             Bool,
    observed_raw_names          String,
    source_listing_count        Int64,
    canonical_opportunity_count Int64,
    active_opportunity_count    Int64,
    has_canonical_opportunities Bool
)
ENGINE = MergeTree()
ORDER BY (has_canonical_opportunities, organization_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_organizations
AS matchpoint_analytics.dim_organizations;

-- 3. dim_locations (Grain: 1 row per standardized location_key)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_locations
(
    location_key                String,
    location_display            String,
    standardized_city           Nullable(String),
    standardized_governorate    Nullable(String),
    standardized_country        Nullable(String),
    country_code                LowCardinality(Nullable(String)),
    is_online_location_label    Bool,
    is_standardized_mapping     Bool,
    observed_raw_locations      String,
    source_listing_count        Int64,
    canonical_opportunity_count Int64,
    active_opportunity_count    Int64,
    has_canonical_opportunities Bool
)
ENGINE = MergeTree()
ORDER BY (has_canonical_opportunities, coalesce(country_code, ''), location_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_locations
AS matchpoint_analytics.dim_locations;

-- 4. dim_skills (Grain: 1 row per standardized candidate skill_key, ADR-007)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_skills
(
    skill_key                   String,
    skill_name                  String,
    skill_group                 LowCardinality(Nullable(String)),
    is_alias_mapped             Bool,
    is_candidate_skill          Bool,
    observed_raw_skills         String,
    source_listing_count        Int64,
    canonical_opportunity_count Int64,
    active_opportunity_count    Int64
)
ENGINE = MergeTree()
ORDER BY (coalesce(skill_group, ''), skill_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_skills
AS matchpoint_analytics.dim_skills;

-- 5. dim_categories (Grain: 1 row per normalized category_key, ADR-007)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_categories
(
    category_key                String,
    category_name               String,
    observed_raw_categories     String,
    source_listing_count        Int64,
    canonical_opportunity_count Int64,
    active_opportunity_count    Int64
)
ENGINE = MergeTree()
ORDER BY (category_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_categories
AS matchpoint_analytics.dim_categories;

-- 6. dim_dates (Grain: 1 row per UTC calendar_date, date_key YYYYMMDD)
CREATE TABLE IF NOT EXISTS matchpoint_analytics.dim_dates
(
    date_key                          Int32,
    calendar_date                     Date32,
    year                              Int32,
    quarter                           Int32,
    month                             Int32,
    month_name                        LowCardinality(String),
    week_of_year                      Int32,
    day_of_month                      Int32,
    iso_day_of_week                   Int32,
    day_name                          LowCardinality(String),
    is_egypt_weekend                  Bool,
    is_within_standard_calendar_range Bool
)
ENGINE = MergeTree()
ORDER BY (date_key);

CREATE TABLE IF NOT EXISTS matchpoint_analytics.stg_dim_dates
AS matchpoint_analytics.dim_dates;
