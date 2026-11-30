# MATCHPOINT — ClickHouse Analytical Layer (Phase Zero: Discovery, Mapping & ADRs)

- **Baseline Commit:** `0135616` (`main` — Post-Warehouse Merge)
- **Data Contract Version:** `v3.0.0` (ADR-050)
- **Target Database:** `matchpoint_analytics` (`clickhouse/clickhouse-server:25.8.33.6`)
- **Source Database:** `matchpoint` (`postgres:16`, `gold` schema — 20 dbt models)
- **Owners:** Ramadan (Analytical Modeling & Performance), Andrew (Infrastructure, Loader & Orchestration)

---

## 1. Architecture Inventory (Deliverable 1)

| Component | Version / Detail | Current State |
|---|---|---|
| PostgreSQL Source | `postgres:16` (`matchpoint_postgres`, port `5432`) | Running & healthy; `gold` schema defines 20 dbt models (6 Dims, 3 Facts, 4 Bridges, 7 Marts). Local dev volume currently awaiting initial dbt run. |
| ClickHouse Target | `clickhouse/clickhouse-server:25.8.33.6` (`matchpoint_clickhouse`, ports `8123`, `9000`) | Running; database `matchpoint_analytics` created; 0 tables created yet. |
| Canonical Fact | `gold.fct_opportunities` (60 columns) | 1 row = 1 unique canonical `opportunity_id` (`UUID`). |
| Source Audit Fact | `gold.fct_opportunity_sources` (24 columns) | 1 row = 1 accepted `source_listing_id` (`UUID`). Used for attribution & overlap only. |
| Operational Fact | `gold.fct_collection_runs` (24 columns) | 1 row = 1 scraper `run_id` (`UUID`). |
| Conformed Dimensions | `dim_sources` (8 rows fixed), `dim_organizations`, `dim_locations`, `dim_skills`, `dim_categories`, `dim_dates` | All dimension keys deterministic (`TEXT` SHA-256, `TEXT` slug, or `INTEGER YYYYMMDD`). |
| Canonical Bridges | `bridge_opportunity_skills`, `bridge_opportunity_categories`, `bridge_opportunity_work_modes`, `bridge_opportunity_employment_types` | Many-to-many deduplicated relationships; emit 0 rows for `NULL` or `[]`. |
| Pre-Aggregated Marts | 7 `mart_*` tables | Small pre-aggregated tables enforcing strict additivity rules. |

---

## 2. ClickHouse Architecture Decision Records (Deliverable 4)

### ADR-051: Table Engine & Loading Synchronization Strategy (`MergeTree` + Atomic Release Pointer)
- **Decision:** All 20 analytical tables in `matchpoint_analytics` use the **`MergeTree`** engine paired with immutable release-specific tables and a single atomic active-release pointer managed by Andrew's loader.
- **Rationale:**
  1. `dbt` materializes Gold models statelessly (`gold_data_dictionary.md §2.1`); late-arriving higher-authority sources can shift a canonical `opportunity_id` to a new anchor, invalidating the old UUID.
  2. `ReplacingMergeTree` deduplicates asynchronously during background merges and does not handle deleted/re-anchored canonical IDs without tombstone markers or `FINAL` query penalties.
  3. Full snapshot loading into release-specific tables followed by row-count/key validation and one atomic pointer exchange guarantees release-consistent reads without relying on non-atomic multi-entity renames.

### ADR-052: Data Type & Nullability Mapping Rules
- **UUID:** PostgreSQL `UUID` -> ClickHouse `UUID`.
- **Strings & LowCardinality:** High-cardinality text (`title`, `description`, `source_url`, SHA-256 keys) -> `String`. Bounded low-cardinality enums/codes (`source_name`, `opportunity_type`, `effective_status`, `currency`, `salary_period`, `country_code`, `work_mode`, `employment_type`, `match_method`, `run_status`) -> `LowCardinality(String)` (or `LowCardinality(Nullable(String))` when nullable).
- **Booleans:** PostgreSQL `BOOLEAN` -> ClickHouse `Bool`.
- **Integers:** `INTEGER` -> `Int32` (or `UInt32` for `date_key` `YYYYMMDD`); `BIGINT` -> `Int64`.
- **Decimals:** `salary_min`, `salary_max`, `salary_midpoint` -> `Nullable(Decimal(14, 2))`; `experience_years_min`, `experience_years_max` -> `Nullable(Decimal(5, 2))`; `run_duration_seconds` -> `Nullable(Decimal(12, 2))`; `invalid_record_rate`, `share_of_opportunities_with_skills` -> `Nullable(Decimal(6, 4))`.
- **Timestamps & Dates:** `TIMESTAMPTZ` -> `DateTime64(6, 'UTC')` (or `Nullable(DateTime64(6, 'UTC'))`) to preserve PostgreSQL microseconds; `DATE` -> `Date32` (to safely accommodate outlier dates like `1970-01-01` and `9999-12-31` in `dim_dates`).
- **JSONB Arrays:** Preserved as `String` (or `Nullable(String)`) containing serialized JSON in ClickHouse so `NULL` vs `'[]'` distinction (`ADR-011`) is never lost (ClickHouse `Array` columns cannot be `Nullable`). Analytical queries use the normalized `bridge_opportunity_*` tables rather than parsing JSON strings.

### ADR-053: Sorting Key (`ORDER BY`) & Partitioning Strategy
- **Partitioning Decision:** **No custom `PARTITION BY`** (`tuple()`) on any of the 20 tables in the initial release.
  - **Rationale:** All 20 tables are refreshed atomically as full snapshots; partition pruning is unnecessary at initial dataset scale (< 1M rows), and avoiding high-cardinality or sparse date partitions prevents excessive `parts` creation and `Too many parts` errors.
- **Sorting Key (`ORDER BY`) Design:** Tailored to primary analytical filter and join patterns rather than blindly copying PostgreSQL UUID primary keys:
  - `fct_opportunities`: `ORDER BY (effective_status, opportunity_type, primary_source_name, coalesce(published_date_key, 0), opportunity_id)` — optimizes status/type/source dashboard slices and time-series scans while keeping `opportunity_id` as deterministic tie-breaker.
  - `fct_opportunity_sources`: `ORDER BY (source_name, match_method, opportunity_id, source_listing_id)` — optimizes source audit & overlap joins.
  - `fct_collection_runs`: `ORDER BY (source_name, started_date_key, run_id)` — optimizes operational telemetry by source and date.
  - `bridge_opportunity_skills`: `ORDER BY (skill_key, opportunity_id)` — optimizes skill-demand aggregation and reverse lookup from `dim_skills` to `fct_opportunities`.
  - `bridge_opportunity_categories`: `ORDER BY (category_key, opportunity_id)`.
  - `bridge_opportunity_work_modes`: `ORDER BY (work_mode, opportunity_id)`.
  - `bridge_opportunity_employment_types`: `ORDER BY (employment_type, opportunity_id)`.
  - Dimensions & Marts: Ordered by their natural lookup/filter keys (`date_key`, `source_name`, `organization_key`, `location_key`, `skill_key`, `category_key`, etc.).

### ADR-054: Analytical Serving Views & Power BI Semantic Guardrails
- **Decision:** Expose curated `vw_*` analytical views in `matchpoint_analytics` for Power BI consumption alongside base tables, enforcing:
  1. `vw_dim_dates_standard`: pre-filtered `WHERE is_within_standard_calendar_range = true` for trend visuals (`ADR-006`).
  2. `vw_dim_organizations_active` & `vw_dim_locations_active`: pre-filtered `WHERE has_canonical_opportunities = true` for clean slicers.
  3. Avoid blanket bi-directional (`Both`) cross-filtering across multiple bridges simultaneously in Power BI to prevent ambiguous filter paths; prefer single-directional relationships with explicit `TREATAS` DAX measures or dedicated bridge visuals.

---

## 3. Source-to-Target Table Inventory (Deliverable 3 Summary)

| # | PostgreSQL Source (`gold.*`) | ClickHouse Target (`matchpoint_analytics.*`) | Grain (1 Row =) | Engine | ORDER BY |
|---|---|---|---|---|---|
| 1 | `gold.dim_sources` | `dim_sources` | 1 approved `source_name` (8 rows) | `MergeTree` | `(source_authority_rank, source_name)` |
| 2 | `gold.dim_organizations` | `dim_organizations` | 1 standardized `organization_key` | `MergeTree` | `(has_canonical_opportunities, organization_key)` |
| 3 | `gold.dim_locations` | `dim_locations` | 1 standardized `location_key` | `MergeTree` | `(has_canonical_opportunities, coalesce(country_code, ''), location_key)` |
| 4 | `gold.dim_skills` | `dim_skills` | 1 standardized `skill_key` | `MergeTree` | `(coalesce(skill_group, ''), skill_key)` |
| 5 | `gold.dim_categories` | `dim_categories` | 1 normalized `category_key` | `MergeTree` | `(category_key)` |
| 6 | `gold.dim_dates` | `dim_dates` | 1 UTC `calendar_date` (`date_key`) | `MergeTree` | `(date_key)` |
| 7 | `gold.fct_opportunities` | `fct_opportunities` | 1 canonical `opportunity_id` | `MergeTree` | `(effective_status, opportunity_type, primary_source_name, coalesce(published_date_key, 0), opportunity_id)` |
| 8 | `gold.fct_opportunity_sources` | `fct_opportunity_sources` | 1 accepted `source_listing_id` | `MergeTree` | `(source_name, match_method, opportunity_id, source_listing_id)` |
| 9 | `gold.fct_collection_runs` | `fct_collection_runs` | 1 collection `run_id` | `MergeTree` | `(source_name, started_date_key, run_id)` |
| 10 | `gold.bridge_opportunity_skills` | `bridge_opportunity_skills` | 1 `(opportunity_id, skill_key)` | `MergeTree` | `(skill_key, opportunity_id)` |
| 11 | `gold.bridge_opportunity_categories` | `bridge_opportunity_categories` | 1 `(opportunity_id, category_key)` | `MergeTree` | `(category_key, opportunity_id)` |
| 12 | `gold.bridge_opportunity_work_modes` | `bridge_opportunity_work_modes` | 1 `(opportunity_id, work_mode)` | `MergeTree` | `(work_mode, opportunity_id)` |
| 13 | `gold.bridge_opportunity_employment_types` | `bridge_opportunity_employment_types` | 1 `(opportunity_id, employment_type)` | `MergeTree` | `(employment_type, opportunity_id)` |
| 14 | `gold.mart_opportunities_by_source` | `mart_opportunities_by_source` | 1 `source_name` (8 rows) | `MergeTree` | `(source_authority_rank, source_name)` |
| 15 | `gold.mart_opportunities_by_category` | `mart_opportunities_by_category` | 1 active `category_key` | `MergeTree` | `(category_key)` |
| 16 | `gold.mart_opportunities_by_location` | `mart_opportunities_by_location` | 1 active `location_key` + `'unreported'` | `MergeTree` | `(is_unreported_location, coalesce(country_code, ''), location_key)` |
| 17 | `gold.mart_opportunities_by_work_mode` | `mart_opportunities_by_work_mode` | 1 `(opportunity_type, work_mode)` | `MergeTree` | `(opportunity_type, work_mode)` |
| 18 | `gold.mart_opportunities_by_employment_type` | `mart_opportunities_by_employment_type` | 1 `(opportunity_type, employment_type)` | `MergeTree` | `(opportunity_type, employment_type)` |
| 19 | `gold.mart_skill_demand` | `mart_skill_demand` | 1 active `skill_key` | `MergeTree` | `(coalesce(skill_group, ''), skill_key)` |
| 20 | `gold.mart_opportunity_lifecycle_trends` | `mart_opportunity_lifecycle_trends` | 1 `(published_date_key, opportunity_type, effective_status)` | `MergeTree` | `(published_date_key, opportunity_type, effective_status)` |

---

## 4. Shared Loader & Safe Publication Contract (Ramadan <-> Andrew)

1. **Staging Tables:** For every target table `<table_name>`, a twin staging table `stg_<table_name>` with identical schema is maintained.
2. **Atomic Swap Sequence:**
   - Truncate `stg_<table_name>`.
   - Batch-insert validated snapshot from PostgreSQL `gold.<table_name>`.
   - Assert exact row-count parity (`COUNT(*)`) and distinct business-key parity against PostgreSQL `gold.<table_name>`.
   - Execute `EXCHANGE TABLES matchpoint_analytics.<table_name> AND matchpoint_analytics.stg_<table_name>` once **all 20 tables** pass validation.
3. **JSONB Null Preservation:** Loader serializes PostgreSQL `JSONB` columns as UTF-8 JSON strings (`json.dumps(val)` when `val is not None`, else `None`) so ClickHouse preserves `NULL` vs `'[]'`.
