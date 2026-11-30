# MATCHPOINT — Shared ClickHouse Schema Contract (Ramadan & Andrew)

- **Contract Status:** Draft for Joint Review & Approval (Ramadan & Andrew)
- **Baseline Commit:** `0135616` (`main` — Post-Warehouse Merge)
- **Upstream Data Contract:** `v3.0.0` (`ADR-050`)
- **Source Schema:** PostgreSQL 16 (`matchpoint.gold` — 20 dbt models)
- **Target Database:** ClickHouse `25.8.33.6` (`matchpoint_analytics`)

---

## 1. Governance & Ownership Boundary

1. **Ramadan (Analytical Modeling & Performance Owner):** Owns analytical table schemas, engines, primary/sorting keys, partitioning, analytical views (`vw_*`), KPI SQL definitions, query optimization, and benchmarks (`clickhouse/migrations/`, `clickhouse/queries/`, `clickhouse/benchmarks/`, `analytics/`).
2. **Andrew (Infrastructure & Integration Owner):** Owns ClickHouse Docker/user configuration, PostgreSQL read-only extraction, batch loading into `stg_*`, validation gates, atomic publication (`EXCHANGE TABLES`), error recovery, and Airflow DAG integration (`clickhouse/config/`, `clickhouse/loaders/`, `clickhouse/validation/`, `airflow/`).
3. **Change Control Rule:** Neither engineer may modify table names, column names, column data types, nullability, or staging swap conventions independently after approval without updating this document and notifying the other engineer.

---

## 2. Type Mapping, NULL Handling & Date Semantics

| PostgreSQL Type (`gold.*`) | ClickHouse Target Type | Conversion, NULL & Precision Semantics |
|---|---|---|
| `UUID` | `UUID` | Preserved verbatim (`NOT NULL` across all PK/FK UUIDs in Gold). |
| `TEXT` (High-Cardinality / Keys) | `String` (or `Nullable(String)`) | Preserved verbatim with UTF-8 (Arabic & English). Empty string `''` is never substituted for `NULL`. |
| `TEXT` (Bounded Enums / Codes) | `LowCardinality(String)` (or `LowCardinality(Nullable(String))`) | Used for bounded domains (`source_name`, `opportunity_type`, `effective_status`, `currency`, `salary_period`, `country_code`, `work_mode`, `employment_type`, `match_method`, `run_status`, `skill_source_type`, `month_name`, `day_name`). |
| `BOOLEAN` | `Bool` | Preserved verbatim (`true` / `false`). |
| `INTEGER` (Date Surrogate Key) | `Int32` | UTC `YYYYMMDD` integer (`published_date_key`, `deadline_date_key`, `first_seen_date_key`, `last_seen_date_key`, `started_date_key`, `date_key`). `Nullable(Int32)` when nullable. |
| `INTEGER` (Counters / Ranks) | `Int32` | Preserved verbatim (`source_authority_rank`, `content_version`, `records_*`, calendar parts). |
| `BIGINT` | `Int64` | Preserved verbatim (`source_listing_count`, `canonical_opportunity_count`, etc.). |
| `NUMERIC` (Salaries) | `Nullable(Decimal(14, 2))` | `salary_min`, `salary_max`, `salary_midpoint`. `NULL` is strictly preserved (never `0.00`). |
| `NUMERIC` (Experience Years) | `Nullable(Decimal(5, 2))` | `experience_years_min`, `experience_years_max`. |
| `NUMERIC` (Duration Seconds) | `Nullable(Decimal(12, 2))` | `run_duration_seconds`. |
| `NUMERIC` (Rates / Shares) | `Nullable(Decimal(6, 4))` | `invalid_record_rate`, `share_of_opportunities_with_skills`. |
| `DATE` | `Date32` | Used in `dim_dates.calendar_date` and `mart_opportunity_lifecycle_trends.published_date` to support outlier dates (`1970-01-01` to `9999-12-31`). |
| `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` (or `Nullable(DateTime64(6, 'UTC'))`) | All timestamps stored explicitly in `'UTC'` with PostgreSQL microsecond precision. Missing or uncertain dates remain `NULL` (`ADR-006`). |
| `JSONB` (Arrays / Audit Objects) | `String` (or `Nullable(String)`) | Serialized as UTF-8 JSON text by the loader (`json.dumps(val)` if not `None`, else `None`). Preserves the contract distinction between `NULL` (unreported) and `'[]'` (confirmed empty) per `ADR-011`. |

---

## 3. Refresh, Integrity & Safe Publication Strategy

1. **Refresh Strategy — Full Snapshot Refresh:**
   - All 20 Gold models are materialized statelessly by `dbt` (`gold_data_dictionary.md §2.1`), where late-arriving higher-authority listings can shift canonical `opportunity_id` anchors.
   - Therefore, ClickHouse is refreshed via **Full Snapshot Refresh** after `dbt build` and warehouse validation succeed.
2. **Immutable Release Tables:**
   - The loader creates one release-specific table for each of the 20 Gold tables and never mutates a validated release table in place.
3. **Atomic Publication Pointer:**
   - The loader loads the validated PostgreSQL Gold snapshot in configurable batches and verifies exact row-count parity and distinct business-key parity for every table.
   - Only after **all 20 tables** pass validation does it atomically exchange one single-row `__active_release` pointer table. Consumers resolve that pointer once and use the resulting release id for the complete request or refresh.
   - The previous pointer and release tables are retained for rollback; multi-entity `RENAME TABLE` is not used because ClickHouse may partially execute it.
4. **Engine & Partitioning Standard:**
   - **Engine:** `MergeTree()` across all 20 tables and 20 staging twins.
   - **Partitioning:** No custom `PARTITION BY` (`tuple()`) on any table in v1.0, preventing `Too many parts` overhead during full-snapshot swaps at current scale.

---

## 4. Complete Column-by-Column Schema Contract (20 Tables)

### Part A — Conformed Dimensions (6 Tables)

#### 4.1 `dim_sources`
- **Source:** `gold.dim_sources` | **Grain:** 1 row per approved `source_name` (always 8 rows)
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(source_authority_rank, source_name)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `source_name` | `TEXT` | `LowCardinality(String)` | No | Business PK |
| `source_display_name` | `TEXT` | `String` | No | Attribute |
| `source_authority_rank` | `INTEGER` | `Int32` | No | Sort Key (1) |
| `collection_approach` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `source_listing_count` | `BIGINT` | `Int64` | No | Measure |
| `canonical_participating_count` | `BIGINT` | `Int64` | No | Measure (Non-additive) |
| `canonical_primary_count` | `BIGINT` | `Int64` | No | Measure (Additive) |
| `total_collection_runs` | `BIGINT` | `Int64` | No | Measure |
| `completed_collection_runs` | `BIGINT` | `Int64` | No | Measure |
| `earliest_seen_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Lineage |
| `latest_seen_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Lineage |
| `latest_run_started_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Lineage |

#### 4.2 `dim_organizations`
- **Source:** `gold.dim_organizations` | **Grain:** 1 row per unique `organization_key`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(has_canonical_opportunities, organization_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `organization_key` | `TEXT` | `String` | No | Business PK / Sort Key (2) |
| `organization_name` | `TEXT` | `String` | No | Attribute |
| `is_alias_mapped` | `BOOLEAN` | `Bool` | No | Flag |
| `observed_raw_names` | `JSONB` | `String` | No | JSON Array String |
| `source_listing_count` | `BIGINT` | `Int64` | No | Measure |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | Measure |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | Measure |
| `has_canonical_opportunities` | `BOOLEAN` | `Bool` | No | Sort Key (1) |

#### 4.3 `dim_locations`
- **Source:** `gold.dim_locations` | **Grain:** 1 row per unique `location_key`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(has_canonical_opportunities, coalesce(country_code, ''), location_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `location_key` | `TEXT` | `String` | No | Business PK / Sort Key (3) |
| `location_display` | `TEXT` | `String` | No | Attribute |
| `standardized_city` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_governorate` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_country` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `country_code` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Sort Key (2) |
| `is_online_location_label` | `BOOLEAN` | `Bool` | No | Flag |
| `is_standardized_mapping` | `BOOLEAN` | `Bool` | No | Flag |
| `observed_raw_locations` | `JSONB` | `String` | No | JSON Array String |
| `source_listing_count` | `BIGINT` | `Int64` | No | Measure |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | Measure |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | Measure |
| `has_canonical_opportunities` | `BOOLEAN` | `Bool` | No | Sort Key (1) |

#### 4.4 `dim_skills`
- **Source:** `gold.dim_skills` | **Grain:** 1 row per unique candidate `skill_key` (`ADR-007`)
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(coalesce(skill_group, ''), skill_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `skill_key` | `TEXT` | `String` | No | Business PK / Sort Key (2) |
| `skill_name` | `TEXT` | `String` | No | Attribute |
| `skill_group` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Sort Key (1) |
| `is_alias_mapped` | `BOOLEAN` | `Bool` | No | Flag |
| `is_candidate_skill` | `BOOLEAN` | `Bool` | No | Flag (`ADR-007`) |
| `observed_raw_skills` | `JSONB` | `String` | No | JSON Array String |
| `source_listing_count` | `BIGINT` | `Int64` | No | Measure |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | Measure (Non-additive) |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | Measure (Non-additive) |

#### 4.5 `dim_categories`
- **Source:** `gold.dim_categories` | **Grain:** 1 row per unique `category_key` (`ADR-007`)
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(category_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `category_key` | `TEXT` | `String` | No | Business PK / Sort Key (1) |
| `category_name` | `TEXT` | `String` | No | Attribute |
| `observed_raw_categories` | `JSONB` | `String` | No | JSON Array String |
| `source_listing_count` | `BIGINT` | `Int64` | No | Measure |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | Measure (Non-additive) |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | Measure (Non-additive) |

#### 4.6 `dim_dates`
- **Source:** `gold.dim_dates` | **Grain:** 1 row per UTC `calendar_date` (`date_key`)
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(date_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `date_key` | `INTEGER` | `Int32` | No | Business PK / Sort Key (1) |
| `calendar_date` | `DATE` | `Date32` | No | Attribute |
| `year` | `INTEGER` | `Int32` | No | Attribute |
| `quarter` | `INTEGER` | `Int32` | No | Attribute |
| `month` | `INTEGER` | `Int32` | No | Attribute |
| `month_name` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `week_of_year` | `INTEGER` | `Int32` | No | Attribute |
| `day_of_month` | `INTEGER` | `Int32` | No | Attribute |
| `iso_day_of_week` | `INTEGER` | `Int32` | No | Attribute |
| `day_name` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `is_egypt_weekend` | `BOOLEAN` | `Bool` | No | Flag |
| `is_within_standard_calendar_range` | `BOOLEAN` | `Bool` | No | Outlier Guard Flag |

---

### Part B — Core Facts & Canonical Bridges (7 Tables)

#### 4.7 `fct_opportunities`
- **Source:** `gold.fct_opportunities` | **Grain:** 1 row per unique canonical `opportunity_id`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(effective_status, opportunity_type, primary_source_name, coalesce(published_date_key, 0), opportunity_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `opportunity_id` | `UUID` | `UUID` | No | Business PK / Sort Key (5) |
| `primary_source_listing_id` | `UUID` | `UUID` | No | FK (`fct_opportunity_sources`) |
| `primary_source_name` | `TEXT` | `LowCardinality(String)` | No | FK / Sort Key (3) |
| `primary_source_url` | `TEXT` | `String` | No | Attribute |
| `organization_key` | `TEXT` | `Nullable(String)` | Yes | FK (`dim_organizations`) |
| `location_key` | `TEXT` | `Nullable(String)` | Yes | FK (`dim_locations`) |
| `published_date_key` | `INTEGER` | `Nullable(Int32)` | Yes | FK / Sort Key (4, coalesced) |
| `deadline_date_key` | `INTEGER` | `Nullable(Int32)` | Yes | FK (`dim_dates`) |
| `first_seen_date_key` | `INTEGER` | `Int32` | No | FK (`dim_dates`) |
| `last_seen_date_key` | `INTEGER` | `Int32` | No | FK (`dim_dates`) |
| `title` | `TEXT` | `String` | No | Attribute |
| `organization` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `description` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `opportunity_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (2) |
| `location_display` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_city` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_governorate` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_country` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `country_code` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `is_online_location_label` | `BOOLEAN` | `Bool` | No | Flag |
| `applicant_eligibility_raw` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `experience_level` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `experience_level_raw` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `experience_years_min` | `NUMERIC` | `Nullable(Decimal(5, 2))` | Yes | Measure |
| `experience_years_max` | `NUMERIC` | `Nullable(Decimal(5, 2))` | Yes | Measure |
| `education_level` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `requirements` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `salary_min` | `NUMERIC` | `Nullable(Decimal(14, 2))` | Yes | Measure |
| `salary_max` | `NUMERIC` | `Nullable(Decimal(14, 2))` | Yes | Measure |
| `salary_midpoint` | `NUMERIC` | `Nullable(Decimal(14, 2))` | Yes | Measure |
| `currency` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `salary_period` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `published_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Date |
| `published_at_raw` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `published_at_precision` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `deadline` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Date |
| `deadline_raw` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `deadline_precision` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `is_deadline_reliable` | `BOOLEAN` | `Bool` | No | Flag |
| `effective_status` | `TEXT` | `LowCardinality(String)` | No | Sort Key (1) |
| `primary_effective_status` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `primary_observed_status` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `observed_effective_statuses` | `JSONB` | `String` | No | JSON Array String |
| `lifecycle_evaluated_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Metadata |
| `is_active` | `BOOLEAN` | `Bool` | No | Flag |
| `is_expired` | `BOOLEAN` | `Bool` | No | Flag |
| `is_closed` | `BOOLEAN` | `Bool` | No | Flag |
| `is_unknown_status` | `BOOLEAN` | `Bool` | No | Flag |
| `has_disclosed_salary` | `BOOLEAN` | `Bool` | No | Flag |
| `is_multi_source` | `BOOLEAN` | `Bool` | No | Flag |
| `source_count` | `BIGINT` | `Int64` | No | Measure |
| `source_names` | `JSONB` | `String` | No | JSON Array String |
| `all_source_urls` | `JSONB` | `String` | No | JSON Array String |
| `match_methods_present` | `JSONB` | `String` | No | JSON Array String |
| `has_source_attribute_conflicts` | `BOOLEAN` | `Bool` | No | Flag |
| `conflicting_attributes` | `JSONB` | `String` | No | JSON Array String |
| `work_modes` | `Nullable(String)` | `Nullable(String)` | Yes | Preserved JSON (`NULL` vs `'[]'`) |
| `employment_types` | `Nullable(String)` | `Nullable(String)` | Yes | Preserved JSON (`NULL` vs `'[]'`) |
| `categories` | `Nullable(String)` | `Nullable(String)` | Yes | Preserved JSON (`NULL` vs `'[]'`) |
| `required_skills` | `Nullable(String)` | `Nullable(String)` | Yes | Preserved JSON (`NULL` vs `'[]'`) |
| `first_seen_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Lineage |
| `last_seen_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Lineage |
| `latest_collected_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Lineage |

#### 4.8 `fct_opportunity_sources`
- **Source:** `gold.fct_opportunity_sources` | **Grain:** 1 row per accepted `source_listing_id`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(source_name, match_method, opportunity_id, source_listing_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `source_listing_id` | `UUID` | `UUID` | No | Business PK / Sort Key (4) |
| `opportunity_id` | `UUID` | `UUID` | No | FK / Sort Key (3) |
| `source_name` | `TEXT` | `LowCardinality(String)` | No | FK / Sort Key (1) |
| `source_opportunity_id` | `TEXT` | `String` | No | Attribute |
| `source_identity_key` | `TEXT` | `String` | No | Attribute |
| `source_url` | `TEXT` | `String` | No | Attribute |
| `external_application_url_raw` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `canonical_anchor_key` | `TEXT` | `String` | No | Audit |
| `match_method` | `TEXT` | `LowCardinality(String)` | No | Sort Key (2) |
| `match_evidence` | `JSONB` | `String` | No | JSON Audit String |
| `is_primary_source` | `BOOLEAN` | `Bool` | No | Flag |
| `source_authority_rank` | `INTEGER` | `Int32` | No | Attribute |
| `completeness_score` | `INTEGER` | `Int32` | No | Attribute |
| `source_title` | `TEXT` | `String` | No | Attribute |
| `source_organization` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `source_opportunity_type` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `source_location_display` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `observed_status` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `effective_status` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `first_seen_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Lineage |
| `last_seen_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Lineage |
| `content_hash` | `TEXT` | `String` | No | Lineage |
| `content_version` | `INTEGER` | `Int32` | No | Lineage |
| `last_collection_run_id` | `UUID` | `UUID` | No | FK (`fct_collection_runs`) |

#### 4.9 `fct_collection_runs`
- **Source:** `gold.fct_collection_runs` | **Grain:** 1 row per collection `run_id`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(source_name, started_date_key, run_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `run_id` | `UUID` | `UUID` | No | Business PK / Sort Key (3) |
| `source_name` | `TEXT` | `LowCardinality(String)` | No | FK / Sort Key (1) |
| `collection_scope` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `collection_mode` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `run_status` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `started_at` | `TIMESTAMPTZ` | `DateTime64(6, 'UTC')` | No | Date |
| `finished_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Date |
| `started_date_key` | `INTEGER` | `Int32` | No | FK / Sort Key (2) |
| `run_duration_seconds` | `NUMERIC` | `Nullable(Decimal(12, 2))` | Yes | Measure |
| `records_received` | `INTEGER` | `Int32` | No | Measure |
| `records_inserted` | `INTEGER` | `Int32` | No | Measure |
| `records_updated` | `INTEGER` | `Int32` | No | Measure |
| `records_unchanged` | `INTEGER` | `Int32` | No | Measure |
| `records_invalid` | `INTEGER` | `Int32` | No | Measure |
| `records_stale` | `INTEGER` | `Int32` | No | Measure |
| `records_conflicted` | `INTEGER` | `Int32` | No | Measure |
| `persisted_invalid_record_count` | `BIGINT` | `Int64` | No | Measure |
| `persisted_vs_reported_invalid_diff` | `BIGINT` | `Int64` | No | Audit Measure |
| `has_invalid_counter_anomaly` | `BOOLEAN` | `Bool` | No | Flag |
| `invalid_record_rate` | `NUMERIC` | `Nullable(Decimal(6, 4))` | Yes | Ratio (Non-additive) |
| `is_completed` | `BOOLEAN` | `Bool` | No | Flag |
| `is_failed` | `BOOLEAN` | `Bool` | No | Flag |
| `contract_version` | `TEXT` | `LowCardinality(String)` | No | Metadata |
| `hash_version` | `INTEGER` | `Int32` | No | Metadata |
| `error_message` | `TEXT` | `Nullable(String)` | Yes | Diagnostics |

#### 4.10 `bridge_opportunity_skills`
- **Source:** `gold.bridge_opportunity_skills` | **Grain:** 1 row per `(opportunity_id, skill_key)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(skill_key, opportunity_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `opportunity_skill_id` | `TEXT` | `String` | No | Business PK |
| `opportunity_id` | `UUID` | `UUID` | No | FK / Sort Key (2) |
| `skill_key` | `TEXT` | `String` | No | FK / Sort Key (1) |
| `skill_name` | `TEXT` | `String` | No | Attribute |
| `skill_group` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Attribute |
| `is_alias_mapped` | `BOOLEAN` | `Bool` | No | Flag |
| `skill_source_type` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `is_candidate_skill` | `BOOLEAN` | `Bool` | No | Flag |
| `supporting_source_count` | `BIGINT` | `Int64` | No | Measure |

#### 4.11 `bridge_opportunity_categories`
- **Source:** `gold.bridge_opportunity_categories` | **Grain:** 1 row per `(opportunity_id, category_key)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(category_key, opportunity_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `opportunity_category_id` | `TEXT` | `String` | No | Business PK |
| `opportunity_id` | `UUID` | `UUID` | No | FK / Sort Key (2) |
| `category_key` | `TEXT` | `String` | No | FK / Sort Key (1) |
| `category_name` | `TEXT` | `String` | No | Attribute |
| `supporting_source_count` | `BIGINT` | `Int64` | No | Measure |

#### 4.12 `bridge_opportunity_work_modes`
- **Source:** `gold.bridge_opportunity_work_modes` | **Grain:** 1 row per `(opportunity_id, work_mode)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(work_mode, opportunity_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `opportunity_work_mode_id` | `TEXT` | `String` | No | Business PK |
| `opportunity_id` | `UUID` | `UUID` | No | FK / Sort Key (2) |
| `work_mode` | `TEXT` | `LowCardinality(String)` | No | Sort Key (1) |

#### 4.13 `bridge_opportunity_employment_types`
- **Source:** `gold.bridge_opportunity_employment_types` | **Grain:** 1 row per `(opportunity_id, employment_type)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(employment_type, opportunity_id)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Key / Role |
|---|---|---|---|---|
| `opportunity_employment_type_id` | `TEXT` | `String` | No | Business PK |
| `opportunity_id` | `UUID` | `UUID` | No | FK / Sort Key (2) |
| `employment_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (1) |

---

### Part C — Pre-Aggregated Analytical Marts (7 Tables)

#### 4.14 `mart_opportunities_by_source`
- **Source:** `gold.mart_opportunities_by_source` | **Grain:** 1 row per `source_name` (8 rows)
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(source_authority_rank, source_name)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `source_name` | `TEXT` | `LowCardinality(String)` | No | Business PK / Sort Key (2) |
| `source_display_name` | `TEXT` | `String` | No | Attribute |
| `source_authority_rank` | `INTEGER` | `Int32` | No | Sort Key (1) |
| `collection_approach` | `TEXT` | `LowCardinality(String)` | No | Attribute |
| `total_source_listings` | `BIGINT` | `Int64` | No | Additive (Listings) |
| `canonical_opportunities_contributed` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `primary_canonical_opportunities` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `multi_source_listings` | `BIGINT` | `Int64` | No | Additive (Listings) |
| `primary_active_opportunities` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `primary_expired_opportunities` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `primary_closed_opportunities` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `primary_unknown_opportunities` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `active_contributed_opportunities` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `expired_contributed_opportunities` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `closed_contributed_opportunities` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `unknown_contributed_opportunities` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `total_runs` | `BIGINT` | `Int64` | No | Additive |
| `completed_runs` | `BIGINT` | `Int64` | No | Additive |
| `failed_runs` | `BIGINT` | `Int64` | No | Additive |
| `total_records_received` | `BIGINT` | `Int64` | No | Additive |
| `total_records_invalid_reported` | `BIGINT` | `Int64` | No | Additive |
| `total_invalid_records_persisted` | `BIGINT` | `Int64` | No | Additive |
| `latest_run_started_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Metadata |
| `latest_seen_at` | `TIMESTAMPTZ` | `Nullable(DateTime64(6, 'UTC'))` | Yes | Metadata |

#### 4.15 `mart_opportunities_by_category`
- **Source:** `gold.mart_opportunities_by_category` | **Grain:** 1 row per active `category_key`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(category_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `category_key` | `TEXT` | `String` | No | Business PK / Sort Key (1) |
| `category_name` | `TEXT` | `String` | No | Attribute |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `expired_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `closed_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `unknown_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `disclosed_salary_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |

#### 4.16 `mart_opportunities_by_location`
- **Source:** `gold.mart_opportunities_by_location` | **Grain:** 1 row per canonical `location_key` + `'unreported'`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(is_unreported_location, coalesce(country_code, ''), location_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `location_key` | `TEXT` | `String` | No | Business PK / Sort Key (3) |
| `location_display` | `TEXT` | `String` | No | Attribute |
| `standardized_city` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_governorate` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `standardized_country` | `TEXT` | `Nullable(String)` | Yes | Attribute |
| `country_code` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Sort Key (2) |
| `is_online_location_label` | `BOOLEAN` | `Bool` | No | Flag |
| `is_standardized_mapping` | `BOOLEAN` | `Bool` | No | Flag |
| `is_unreported_location` | `BOOLEAN` | `Bool` | No | Sort Key (1) |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `expired_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `closed_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `unknown_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |
| `disclosed_salary_opportunity_count` | `BIGINT` | `Int64` | No | **STRICTLY ADDITIVE** |

#### 4.17 `mart_opportunities_by_work_mode`
- **Source:** `gold.mart_opportunities_by_work_mode` | **Grain:** 1 row per `(opportunity_type, work_mode)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(opportunity_type, work_mode)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `work_mode_bucket_key` | `TEXT` | `String` | No | Business PK |
| `opportunity_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (1) |
| `work_mode` | `TEXT` | `LowCardinality(String)` | No | Sort Key (2) |
| `opportunities_with_work_mode_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `active_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `expired_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `closed_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `unknown_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `disclosed_salary_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |

#### 4.18 `mart_opportunities_by_employment_type`
- **Source:** `gold.mart_opportunities_by_employment_type` | **Grain:** 1 row per `(opportunity_type, employment_type)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(opportunity_type, employment_type)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `employment_type_bucket_key` | `TEXT` | `String` | No | Business PK |
| `opportunity_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (1) |
| `employment_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (2) |
| `opportunities_with_employment_type_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `active_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `expired_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `closed_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `unknown_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `disclosed_salary_opportunities_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |

#### 4.19 `mart_skill_demand`
- **Source:** `gold.mart_skill_demand` | **Grain:** 1 row per active candidate `skill_key`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(coalesce(skill_group, ''), skill_key)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `skill_key` | `TEXT` | `String` | No | Business PK / Sort Key (2) |
| `skill_name` | `TEXT` | `String` | No | Attribute |
| `skill_group` | `TEXT` | `LowCardinality(Nullable(String))` | Yes | Sort Key (1) |
| `is_alias_mapped` | `BOOLEAN` | `Bool` | No | Flag |
| `is_candidate_skill` | `BOOLEAN` | `Bool` | No | Flag |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `active_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `expired_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `closed_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `unknown_opportunity_count` | `BIGINT` | `Int64` | No | **NON-ADDITIVE** |
| `share_of_opportunities_with_skills` | `NUMERIC` | `Nullable(Decimal(6, 4))` | Yes | Ratio (**NON-ADDITIVE**) |

#### 4.20 `mart_opportunity_lifecycle_trends`
- **Source:** `gold.mart_opportunity_lifecycle_trends` | **Grain:** 1 row per `(published_date_key, opportunity_type, effective_status)`
- **Engine:** `MergeTree()` | **ORDER BY / PRIMARY KEY:** `(published_date_key, opportunity_type, effective_status)` | **Partitioning:** None

| Column | PG Type | ClickHouse Type | Nullable | Additivity / Role |
|---|---|---|---|---|
| `trend_bucket_key` | `TEXT` | `String` | No | Business PK |
| `published_date_key` | `INTEGER` | `Int32` | No | FK / Sort Key (1) |
| `published_date` | `DATE` | `Date32` | No | Date |
| `published_year` | `INTEGER` | `Int32` | No | Attribute |
| `published_month` | `INTEGER` | `Int32` | No | Attribute |
| `opportunity_type` | `TEXT` | `LowCardinality(String)` | No | Sort Key (2) |
| `effective_status` | `TEXT` | `LowCardinality(String)` | No | Sort Key (3) |
| `canonical_opportunity_count` | `BIGINT` | `Int64` | No | Additive (reliable-published subset) |
| `multi_source_opportunity_count` | `BIGINT` | `Int64` | No | Additive (reliable-published subset) |
| `disclosed_salary_opportunity_count` | `BIGINT` | `Int64` | No | Additive (reliable-published subset) |

---

## 5. Joint Integration & Acceptance Checklist (Ramadan & Andrew)

- [ ] Both Ramadan and Andrew review and approve Sections 1–4 of this contract.
- [ ] All 20 production tables and 20 `stg_*` tables deploy cleanly in `matchpoint_analytics`.
- [ ] Loader transfers all 20 tables from `postgres:16` (`gold.*`) to `clickhouse:25.8` (`matchpoint_analytics.*`) with exact `COUNT(*)` and business-key parity.
- [ ] `NULL` vs `'[]'` JSON array semantics and UTC timestamps match PostgreSQL Gold 100%.
- [ ] Interrupted/failed load preserves the previously published dataset without partial swap.
- [ ] Canonical opportunity counts, status breakdowns, and KPI queries in ClickHouse match PostgreSQL Gold 100%.

---

## 6. Sign-Off

| Role | Engineer | Status | Date |
|---|---|---|---|
| Analytical Modeling & Performance | Ramadan | Proposed | 2026-11-28 |
| Infrastructure & Data Integration | Andrew | Pending Review | — |
