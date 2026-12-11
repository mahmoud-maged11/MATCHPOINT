# Power BI integration handover

## Accepted dataset • December 11, 2026

ClickHouse database `mp_airflow_v3_4a0fb968caaf` has active release `manual__full_egress_acceptance_f2395e2d2_2e648cd256f56ded`. All 20 immutable Gold tables passed PostgreSQL-to-ClickHouse row-count, normalized content fingerprint and business-key multiplicity checks across 151,609 physical rows. Counting across tables includes dimensions, bridges and aggregates. Market coverage is **14,143 canonical opportunities** and **14,181 source listings**. Closure read the catalog again after publication recovery was disabled. All 15 serving views were available. Power BI Desktop, gateway, Service refresh and dashboards have no live acceptance evidence in this phase.

## Coverage and attribution

| Source | Listings | Required live collection | Analytics eligible | Current opportunity eligible |
|---|---:|---|---|---|
| bayt | 0 | No | No | No |
| devpost | 91 | Yes | Yes | Yes |
| egyincs | 8,562 | Yes | Yes | Yes |
| forasna | 0 | No | Yes | No |
| itida | 245 | No | Yes | Yes |
| nti | 294 | Yes | Yes | Yes |
| un_volunteers | 0 | No | No | No |
| wuzzuf | 4,989 | Yes | Yes | Yes |

Four active sources supply five units because EgyIncs has Jobs and Courses. ITIDA’s 245 historical listings retain record-level eligibility without fresh collection evidence. Forasna’s zero is an accepted coverage limitation. The physical registry includes all eight sources. The serving source dimension exposes six analytics-eligible sources. Evaluate operational eligibility on each canonical row. A source-level eligibility flag alone does not assert that an opportunity is active.

## Recommended report design

| Dashboard | Serving inputs and fields | Aggregation and interpretation |
|---|---|---|
| Market Overview | `vw_kpi_executive_summary`, `vw_fct_opportunities` (opportunity_id, primary_source_name, effective_status, published_date_key), `vw_dim_locations_active`, `vw_dim_sources` | Use the single KPI row for release-wide cards. For report slices count distinct canonical IDs. Use source listings for contribution counts. |
| Skills & Career Intelligence | `vw_bridge_opportunity_skills` (opportunity_id, skill_key, skill_source_type), `vw_dim_skills` (skill_group, is_alias_mapped, is_candidate_skill), canonical experience_level and education_level | Group by skill and count distinct opportunity_id. Separate candidate and mapped skills if the question requires it. Membership totals overlap. |
| Salary & Work Environment | Canonical salary_min, salary_max, salary_midpoint, currency, salary_period, has_disclosed_salary, location_key and `vw_bridge_opportunity_work_modes` | Report disclosure denominator explicitly. Compare medians only within compatible currencies and periods. Keep unknown amounts null. Count distinct IDs by work mode. |
| Early Careers & Learning | Canonical opportunity_type, experience_level, education_level, applicant_eligibility_raw, deadline_precision, deadline_calendar_date and `vw_bridge_opportunity_employment_types` | Segment using supplied classifications. Report unknowns. Use reliable deadlines for deadline analysis and preserve source precision. Distinguish courses from jobs and internships. |

## Keys, relationships and KPI definitions

Use single-direction one-to-many relationships from source_name, organization_key, location_key, category_key and skill_key dimensions to their matching fact or bridge columns. Canonical opportunity_id is the one side for all four membership bridges and the source listing fact. Keep primary source attribution separate from participation through listings. For collection history, run_id relates to last_collection_run_id as latest-run provenance only. No membership bridge guarantees exclusivity. Use date_key for published, deadline, first-seen, last-seen and run-start roles with explicitly selected date relationships. The standard date view filters out-of-range dates. Filtered location and organization dimensions can leave unmatched fact keys.

Active KPI = count of canonical rows with both is_active and is_operationally_eligible. Historical-only active uses is_active with operational eligibility false. Expired, closed and unknown use their respective lifecycle flags. Deduplication overlap = multi-source canonical count / total canonical count. Salary disclosure = disclosed canonical count / total canonical count. The serving SQL rounds both fractions to four decimals and uses a null denominator when total is zero. Format fractions as percentages once. Executive cards have release-wide scope and do not respond to model filters without a separately defined calculation. Do not sum preaggregated distinct counts across overlapping source, skill or category groups.

## Connection and refresh requirements

Use an approved ClickHouse connector and a separately provisioned SELECT-only identity limited to the accepted views and release marker. The isolated database has no published host port. Desktop and the Service gateway need an authorized network route and appropriate transport security. Backend and publisher credentials are reserved for their respective services. Connector choice, driver version, gateway mapping, TLS, authentication, scheduled refresh and performance remain for the Power BI owner to validate. Start with an import refresh over one release. Read release_id, table_count and status before and after the complete refresh, require published status, 20 tables and the same identifier in the active pointer and serving marker. Discard a mixed-release refresh. Coordinate the publication window or pin immutable inputs if a multi-query refresh cannot guarantee consistency.

The deployed aliases are pinned to the accepted release. The isolated first-publication provisioner requires absent aliases. A future publication needs a separately validated alias transition and rollback plan before enabling scheduled refresh. Verify names, column order and types against `clickhouse/contracts/powerbi_views.json`, update database mappings in the consumer environment, then reconcile KPIs with the accepted facts. Existing serving contract provisioning passed. Compatibility of a particular PBIP model, relationships, DAX or visuals remains unverified.

## Physical catalog and verified row counts

Each Gold table below is named **logical name + `__release_` + the exact release ID above** in the accepted database. Serving view names are literal. Types and counts below were read from the active environment. Nullable, array, date/time precision and numeric types are part of the interface.

### Immutable tables

#### `bridge_opportunity_categories` · 24,550 rows

One canonical opportunity membership per categories bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_category_id` | `String` |
| `opportunity_id` | `Nullable(UUID)` |
| `category_key` | `Nullable(String)` |
| `category_name` | `Nullable(String)` |
| `supporting_source_count` | `Nullable(Int64)` |

#### `bridge_opportunity_employment_types` · 6,668 rows

One canonical opportunity membership per employment types bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_employment_type_id` | `String` |
| `opportunity_id` | `Nullable(UUID)` |
| `employment_type` | `Nullable(String)` |

#### `bridge_opportunity_skills` · 63,234 rows

One canonical opportunity membership per skills bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_skill_id` | `String` |
| `opportunity_id` | `Nullable(UUID)` |
| `skill_key` | `Nullable(String)` |
| `skill_name` | `Nullable(String)` |
| `skill_group` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `skill_source_type` | `Nullable(String)` |
| `is_candidate_skill` | `Nullable(Bool)` |
| `supporting_source_count` | `Nullable(Int64)` |

#### `bridge_opportunity_work_modes` · 6,330 rows

One canonical opportunity membership per work modes bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_work_mode_id` | `String` |
| `opportunity_id` | `Nullable(UUID)` |
| `work_mode` | `Nullable(String)` |

#### `dim_categories` · 178 rows

Category membership vocabulary by category_key.

| Column | ClickHouse type |
|---|---|
| `category_key` | `String` |
| `category_name` | `Nullable(String)` |
| `observed_raw_categories` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `analytics_source_listing_count` | `Nullable(Int64)` |
| `analytics_canonical_opportunity_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |

#### `dim_dates` · 4,363 rows

Calendar and range flags by date_key.

| Column | ClickHouse type |
|---|---|
| `date_key` | `Int32` |
| `calendar_date` | `Nullable(String)` |
| `year` | `Nullable(Int32)` |
| `quarter` | `Nullable(Int32)` |
| `month` | `Nullable(Int32)` |
| `month_name` | `Nullable(String)` |
| `week_of_year` | `Nullable(Int32)` |
| `day_of_month` | `Nullable(Int32)` |
| `iso_day_of_week` | `Nullable(Int32)` |
| `day_name` | `Nullable(String)` |
| `is_egypt_weekend` | `Nullable(Bool)` |
| `is_within_standard_calendar_range` | `Nullable(Bool)` |

#### `dim_locations` · 764 rows

Geographic labels and mapping coverage by location_key.

| Column | ClickHouse type |
|---|---|
| `location_key` | `String` |
| `location_display` | `Nullable(String)` |
| `standardized_city` | `Nullable(String)` |
| `standardized_governorate` | `Nullable(String)` |
| `standardized_country` | `Nullable(String)` |
| `country_code` | `Nullable(String)` |
| `is_online_location_label` | `Nullable(Bool)` |
| `is_standardized_mapping` | `Nullable(Bool)` |
| `observed_raw_locations` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `analytics_source_listing_count` | `Nullable(Int64)` |
| `analytics_canonical_opportunity_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `has_canonical_opportunities` | `Nullable(Bool)` |

#### `dim_organizations` · 2,239 rows

Organization name normalization by organization_key.

| Column | ClickHouse type |
|---|---|
| `organization_key` | `String` |
| `organization_name` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `observed_raw_names` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `analytics_source_listing_count` | `Nullable(Int64)` |
| `analytics_canonical_opportunity_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `has_canonical_opportunities` | `Nullable(Bool)` |

#### `dim_skills` · 6,095 rows

Skill vocabulary and mapping quality by skill_key.

| Column | ClickHouse type |
|---|---|
| `skill_key` | `String` |
| `skill_name` | `Nullable(String)` |
| `skill_group` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `is_candidate_skill` | `Nullable(Bool)` |
| `observed_raw_skills` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `analytics_source_listing_count` | `Nullable(Int64)` |
| `analytics_canonical_opportunity_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |

#### `dim_sources` · 8 rows

Registry and eligibility at source_name grain.

| Column | ClickHouse type |
|---|---|
| `source_name` | `String` |
| `source_display_name` | `Nullable(String)` |
| `source_authority_rank` | `Nullable(Int32)` |
| `collection_approach` | `Nullable(String)` |
| `is_active_collection` | `Nullable(Bool)` |
| `is_current_opportunity_eligible` | `Nullable(Bool)` |
| `is_analytics_eligible` | `Nullable(Bool)` |
| `active_collection_unit_count` | `Nullable(Int64)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_participating_count` | `Nullable(Int64)` |
| `canonical_primary_count` | `Nullable(Int64)` |
| `total_collection_runs` | `Nullable(Int64)` |
| `completed_collection_runs` | `Nullable(Int64)` |
| `earliest_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_run_started_at` | `Nullable(DateTime64(6, 'UTC'))` |

#### `fct_collection_runs` · 23 rows

One collection run per run_id. Use for operational volumes, durations and failure rates.

| Column | ClickHouse type |
|---|---|
| `run_id` | `UUID` |
| `source_name` | `Nullable(String)` |
| `collection_scope` | `Nullable(String)` |
| `collection_mode` | `Nullable(String)` |
| `run_status` | `Nullable(String)` |
| `started_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `finished_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `started_date_key` | `Nullable(Int32)` |
| `run_duration_seconds` | `Nullable(Decimal(12, 2))` |
| `records_received` | `Nullable(Int64)` |
| `records_inserted` | `Nullable(Int64)` |
| `records_updated` | `Nullable(Int64)` |
| `records_unchanged` | `Nullable(Int64)` |
| `records_invalid` | `Nullable(Int64)` |
| `records_stale` | `Nullable(Int64)` |
| `records_conflicted` | `Nullable(Int64)` |
| `persisted_invalid_record_count` | `Nullable(Int64)` |
| `persisted_vs_reported_invalid_diff` | `Nullable(Int64)` |
| `has_invalid_counter_anomaly` | `Nullable(Bool)` |
| `invalid_record_rate` | `Nullable(Decimal(6, 4))` |
| `is_completed` | `Nullable(Bool)` |
| `is_failed` | `Nullable(Bool)` |
| `contract_version` | `Nullable(String)` |
| `hash_version` | `Nullable(Int32)` |
| `error_message` | `Nullable(String)` |

#### `fct_opportunities` · 14,143 rows

One canonical opportunity per opportunity_id. Use for market size and lifecycle.

| Column | ClickHouse type |
|---|---|
| `opportunity_id` | `UUID` |
| `primary_source_listing_id` | `Nullable(UUID)` |
| `primary_source_name` | `Nullable(String)` |
| `primary_source_url` | `Nullable(String)` |
| `organization_key` | `Nullable(String)` |
| `location_key` | `Nullable(String)` |
| `published_date_key` | `Nullable(Int32)` |
| `deadline_date_key` | `Nullable(Int32)` |
| `first_seen_date_key` | `Nullable(Int32)` |
| `last_seen_date_key` | `Nullable(Int32)` |
| `title` | `Nullable(String)` |
| `organization` | `Nullable(String)` |
| `description` | `Nullable(String)` |
| `opportunity_type` | `Nullable(String)` |
| `location_display` | `Nullable(String)` |
| `standardized_city` | `Nullable(String)` |
| `standardized_governorate` | `Nullable(String)` |
| `standardized_country` | `Nullable(String)` |
| `country_code` | `Nullable(String)` |
| `is_online_location_label` | `Nullable(Bool)` |
| `applicant_eligibility_raw` | `Nullable(String)` |
| `experience_level` | `Nullable(String)` |
| `experience_level_raw` | `Nullable(String)` |
| `experience_years_min` | `Nullable(Decimal(5, 2))` |
| `experience_years_max` | `Nullable(Decimal(5, 2))` |
| `education_level` | `Nullable(String)` |
| `requirements` | `Nullable(String)` |
| `salary_min` | `Nullable(Decimal(14, 2))` |
| `salary_max` | `Nullable(Decimal(14, 2))` |
| `salary_midpoint` | `Nullable(Decimal(14, 2))` |
| `currency` | `Nullable(String)` |
| `salary_period` | `Nullable(String)` |
| `published_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `published_at_raw` | `Nullable(String)` |
| `published_at_precision` | `Nullable(String)` |
| `deadline` | `Nullable(String)` |
| `deadline_raw` | `Nullable(String)` |
| `deadline_precision` | `Nullable(String)` |
| `is_deadline_reliable` | `Nullable(Bool)` |
| `effective_status` | `Nullable(String)` |
| `primary_effective_status` | `Nullable(String)` |
| `primary_observed_status` | `Nullable(String)` |
| `observed_effective_statuses` | `Nullable(String)` |
| `lifecycle_evaluated_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `is_active` | `Nullable(Bool)` |
| `is_expired` | `Nullable(Bool)` |
| `is_closed` | `Nullable(Bool)` |
| `is_unknown_status` | `Nullable(Bool)` |
| `has_disclosed_salary` | `Nullable(Bool)` |
| `is_multi_source` | `Nullable(Bool)` |
| `is_operationally_eligible` | `Nullable(Bool)` |
| `is_analytics_eligible` | `Nullable(Bool)` |
| `source_count` | `Nullable(Int64)` |
| `source_names` | `Nullable(String)` |
| `all_source_urls` | `Nullable(String)` |
| `match_methods_present` | `Nullable(String)` |
| `has_source_attribute_conflicts` | `Nullable(Bool)` |
| `conflicting_attributes` | `Nullable(String)` |
| `work_modes` | `Nullable(String)` |
| `employment_types` | `Nullable(String)` |
| `categories` | `Nullable(String)` |
| `required_skills` | `Nullable(String)` |
| `first_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `last_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_collected_at` | `Nullable(DateTime64(6, 'UTC'))` |

#### `fct_opportunity_sources` · 14,181 rows

One contributing listing per source_listing_id. Use for source attribution and overlap.

| Column | ClickHouse type |
|---|---|
| `source_listing_id` | `UUID` |
| `opportunity_id` | `Nullable(UUID)` |
| `source_name` | `Nullable(String)` |
| `source_opportunity_id` | `Nullable(String)` |
| `source_identity_key` | `Nullable(String)` |
| `source_url` | `Nullable(String)` |
| `external_application_url_raw` | `Nullable(String)` |
| `canonical_anchor_key` | `Nullable(String)` |
| `match_method` | `Nullable(String)` |
| `match_evidence` | `Nullable(String)` |
| `is_primary_source` | `Nullable(Bool)` |
| `source_authority_rank` | `Nullable(Int32)` |
| `completeness_score` | `Nullable(Int32)` |
| `source_title` | `Nullable(String)` |
| `source_organization` | `Nullable(String)` |
| `source_opportunity_type` | `Nullable(String)` |
| `source_location_display` | `Nullable(String)` |
| `observed_status` | `Nullable(String)` |
| `effective_status` | `Nullable(String)` |
| `first_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `last_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `content_hash` | `Nullable(String)` |
| `content_version` | `Nullable(Int32)` |
| `last_collection_run_id` | `Nullable(UUID)` |

#### `mart_opportunities_by_category` · 178 rows

Preaggregated opportunity measures by category. Use the model grain when slicing totals.

| Column | ClickHouse type |
|---|---|
| `category_key` | `String` |
| `category_name` | `Nullable(String)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `expired_opportunity_count` | `Nullable(Int64)` |
| `closed_opportunity_count` | `Nullable(Int64)` |
| `unknown_opportunity_count` | `Nullable(Int64)` |
| `disclosed_salary_opportunity_count` | `Nullable(Int64)` |

#### `mart_opportunities_by_employment_type` · 21 rows

Preaggregated opportunity measures by employment type. Use the model grain when slicing totals.

| Column | ClickHouse type |
|---|---|
| `employment_type_bucket_key` | `String` |
| `opportunity_type` | `Nullable(String)` |
| `employment_type` | `Nullable(String)` |
| `opportunities_with_employment_type_count` | `Nullable(Int64)` |
| `active_opportunities_count` | `Nullable(Int64)` |
| `expired_opportunities_count` | `Nullable(Int64)` |
| `closed_opportunities_count` | `Nullable(Int64)` |
| `unknown_opportunities_count` | `Nullable(Int64)` |
| `disclosed_salary_opportunities_count` | `Nullable(Int64)` |

#### `mart_opportunities_by_location` · 763 rows

Preaggregated opportunity measures by location. Use the model grain when slicing totals.

| Column | ClickHouse type |
|---|---|
| `location_key` | `String` |
| `location_display` | `Nullable(String)` |
| `standardized_city` | `Nullable(String)` |
| `standardized_governorate` | `Nullable(String)` |
| `standardized_country` | `Nullable(String)` |
| `country_code` | `Nullable(String)` |
| `is_online_location_label` | `Nullable(Bool)` |
| `is_standardized_mapping` | `Nullable(Bool)` |
| `is_unreported_location` | `Nullable(Bool)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `expired_opportunity_count` | `Nullable(Int64)` |
| `closed_opportunity_count` | `Nullable(Int64)` |
| `unknown_opportunity_count` | `Nullable(Int64)` |
| `disclosed_salary_opportunity_count` | `Nullable(Int64)` |

#### `mart_opportunities_by_source` · 8 rows

Preaggregated opportunity measures by source. Use the model grain when slicing totals.

| Column | ClickHouse type |
|---|---|
| `source_name` | `String` |
| `source_display_name` | `Nullable(String)` |
| `source_authority_rank` | `Nullable(Int32)` |
| `collection_approach` | `Nullable(String)` |
| `is_active_collection` | `Nullable(Bool)` |
| `is_current_opportunity_eligible` | `Nullable(Bool)` |
| `is_analytics_eligible` | `Nullable(Bool)` |
| `total_source_listings` | `Nullable(Int64)` |
| `canonical_opportunities_contributed` | `Nullable(Int64)` |
| `primary_canonical_opportunities` | `Nullable(Int64)` |
| `multi_source_listings` | `Nullable(Int64)` |
| `primary_active_opportunities` | `Nullable(Int64)` |
| `primary_expired_opportunities` | `Nullable(Int64)` |
| `primary_closed_opportunities` | `Nullable(Int64)` |
| `primary_unknown_opportunities` | `Nullable(Int64)` |
| `active_contributed_opportunities` | `Nullable(Int64)` |
| `expired_contributed_opportunities` | `Nullable(Int64)` |
| `closed_contributed_opportunities` | `Nullable(Int64)` |
| `unknown_contributed_opportunities` | `Nullable(Int64)` |
| `total_runs` | `Nullable(Int64)` |
| `completed_runs` | `Nullable(Int64)` |
| `failed_runs` | `Nullable(Int64)` |
| `total_records_received` | `Nullable(Decimal(38, 18))` |
| `total_records_invalid_reported` | `Nullable(Decimal(38, 18))` |
| `total_invalid_records_persisted` | `Nullable(Decimal(38, 18))` |
| `latest_run_started_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |

#### `mart_opportunities_by_work_mode` · 30 rows

Preaggregated opportunity measures by work mode. Use the model grain when slicing totals.

| Column | ClickHouse type |
|---|---|
| `work_mode_bucket_key` | `String` |
| `opportunity_type` | `Nullable(String)` |
| `work_mode` | `Nullable(String)` |
| `opportunities_with_work_mode_count` | `Nullable(Int64)` |
| `active_opportunities_count` | `Nullable(Int64)` |
| `expired_opportunities_count` | `Nullable(Int64)` |
| `closed_opportunities_count` | `Nullable(Int64)` |
| `unknown_opportunities_count` | `Nullable(Int64)` |
| `disclosed_salary_opportunities_count` | `Nullable(Int64)` |

#### `mart_opportunity_lifecycle_trends` · 1,738 rows

Lifecycle trends by the time and status dimensions listed below.

| Column | ClickHouse type |
|---|---|
| `trend_bucket_key` | `String` |
| `published_date_key` | `Nullable(Int32)` |
| `published_date` | `Nullable(Date32)` |
| `published_year` | `Nullable(Int32)` |
| `published_month` | `Nullable(Int32)` |
| `opportunity_type` | `Nullable(String)` |
| `effective_status` | `Nullable(String)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `multi_source_opportunity_count` | `Nullable(Int64)` |
| `disclosed_salary_opportunity_count` | `Nullable(Int64)` |

#### `mart_skill_demand` · 6,095 rows

Skill-level demand aggregates.

| Column | ClickHouse type |
|---|---|
| `skill_key` | `String` |
| `skill_name` | `Nullable(String)` |
| `skill_group` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `is_candidate_skill` | `Nullable(Bool)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `expired_opportunity_count` | `Nullable(Int64)` |
| `closed_opportunity_count` | `Nullable(Int64)` |
| `unknown_opportunity_count` | `Nullable(Int64)` |
| `share_of_opportunities_with_skills` | `Nullable(Decimal(6, 4))` |

### Serving views

#### `vw_active_release_info` · 1 rows

One release marker for refresh validation.

| Column | ClickHouse type |
|---|---|
| `release_id` | `String` |
| `published_at` | `DateTime64(6, 'UTC')` |
| `table_count` | `Float64` |
| `status` | `String` |
| `view_synced_at_utc` | `DateTime64(6, 'UTC')` |
| `coverage_status` | `String` |

#### `vw_bridge_opportunity_categories` · 24,550 rows

One canonical opportunity membership per categories bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_category_id` | `String` |
| `opportunity_id` | `Nullable(String)` |
| `category_key` | `Nullable(String)` |
| `category_name` | `Nullable(String)` |
| `supporting_source_count` | `Nullable(Int64)` |

#### `vw_bridge_opportunity_employment_types` · 6,668 rows

One canonical opportunity membership per employment types bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_employment_type_id` | `String` |
| `opportunity_id` | `Nullable(String)` |
| `employment_type` | `Nullable(String)` |

#### `vw_bridge_opportunity_skills` · 63,234 rows

One canonical opportunity membership per skills bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_skill_id` | `String` |
| `opportunity_id` | `Nullable(String)` |
| `skill_key` | `Nullable(String)` |
| `skill_name` | `Nullable(String)` |
| `skill_group` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `skill_source_type` | `Nullable(String)` |
| `is_candidate_skill` | `Nullable(Bool)` |
| `supporting_source_count` | `Nullable(Int64)` |

#### `vw_bridge_opportunity_work_modes` · 6,330 rows

One canonical opportunity membership per work modes bridge identity. Use distinct opportunities when aggregating across memberships.

| Column | ClickHouse type |
|---|---|
| `opportunity_work_mode_id` | `String` |
| `opportunity_id` | `Nullable(String)` |
| `work_mode` | `Nullable(String)` |

#### `vw_dim_categories` · 178 rows

Category membership vocabulary by category_key.

| Column | ClickHouse type |
|---|---|
| `category_key` | `String` |
| `category_name` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |

#### `vw_dim_dates_standard` · 4,363 rows

Calendar and range flags by date_key.

| Column | ClickHouse type |
|---|---|
| `date_key` | `Int32` |
| `calendar_date` | `Nullable(Date32)` |
| `year` | `Nullable(Int32)` |
| `quarter` | `Nullable(Int32)` |
| `month` | `Nullable(Int32)` |
| `month_name` | `Nullable(String)` |
| `week_of_year` | `Nullable(Int32)` |
| `day_of_month` | `Nullable(Int32)` |
| `iso_day_of_week` | `Nullable(Int32)` |
| `day_name` | `Nullable(String)` |
| `is_egypt_weekend` | `Nullable(Bool)` |
| `is_within_standard_calendar_range` | `Nullable(Bool)` |

#### `vw_dim_locations_active` · 762 rows

Geographic labels and mapping coverage by location_key.

| Column | ClickHouse type |
|---|---|
| `location_key` | `String` |
| `location_display` | `Nullable(String)` |
| `standardized_city` | `Nullable(String)` |
| `standardized_governorate` | `Nullable(String)` |
| `standardized_country` | `Nullable(String)` |
| `country_code` | `Nullable(String)` |
| `is_online_location_label` | `Nullable(Bool)` |
| `is_standardized_mapping` | `Nullable(Bool)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `has_canonical_opportunities` | `Nullable(Bool)` |

#### `vw_dim_organizations_active` · 2,239 rows

Organization name normalization by organization_key.

| Column | ClickHouse type |
|---|---|
| `organization_key` | `String` |
| `organization_name` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |
| `has_canonical_opportunities` | `Nullable(Bool)` |

#### `vw_dim_skills` · 6,095 rows

Skill vocabulary and mapping quality by skill_key.

| Column | ClickHouse type |
|---|---|
| `skill_key` | `String` |
| `skill_name` | `Nullable(String)` |
| `skill_group` | `Nullable(String)` |
| `is_alias_mapped` | `Nullable(Bool)` |
| `is_candidate_skill` | `Nullable(Bool)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_opportunity_count` | `Nullable(Int64)` |
| `active_opportunity_count` | `Nullable(Int64)` |

#### `vw_dim_sources` · 6 rows

Registry and eligibility at source_name grain.

| Column | ClickHouse type |
|---|---|
| `source_name` | `String` |
| `source_display_name` | `Nullable(String)` |
| `source_authority_rank` | `Nullable(Int32)` |
| `collection_approach` | `Nullable(String)` |
| `source_listing_count` | `Nullable(Int64)` |
| `canonical_participating_count` | `Nullable(Int64)` |
| `canonical_primary_count` | `Nullable(Int64)` |
| `total_collection_runs` | `Nullable(Int64)` |
| `completed_collection_runs` | `Nullable(Int64)` |
| `earliest_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_run_started_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `is_active_collection` | `Nullable(Bool)` |
| `is_current_opportunity_eligible` | `Nullable(Bool)` |
| `is_analytics_eligible` | `Nullable(Bool)` |
| `active_collection_unit_count` | `Nullable(Int64)` |

#### `vw_fct_collection_runs` · 23 rows

One collection run per run_id. Use for operational volumes, durations and failure rates.

| Column | ClickHouse type |
|---|---|
| `run_id` | `String` |
| `source_name` | `Nullable(String)` |
| `collection_scope` | `Nullable(String)` |
| `collection_mode` | `Nullable(String)` |
| `run_status` | `Nullable(String)` |
| `started_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `finished_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `started_date_key` | `Nullable(Int32)` |
| `run_duration_seconds` | `Nullable(Decimal(12, 2))` |
| `records_received` | `Nullable(Int64)` |
| `records_inserted` | `Nullable(Int64)` |
| `records_updated` | `Nullable(Int64)` |
| `records_unchanged` | `Nullable(Int64)` |
| `records_invalid` | `Nullable(Int64)` |
| `records_stale` | `Nullable(Int64)` |
| `records_conflicted` | `Nullable(Int64)` |
| `persisted_invalid_record_count` | `Nullable(Int64)` |
| `persisted_vs_reported_invalid_diff` | `Nullable(Int64)` |
| `has_invalid_counter_anomaly` | `Nullable(Bool)` |
| `invalid_record_rate` | `Nullable(Decimal(6, 4))` |
| `is_completed` | `Nullable(Bool)` |
| `is_failed` | `Nullable(Bool)` |
| `contract_version` | `Nullable(String)` |
| `hash_version` | `Nullable(Int32)` |

#### `vw_fct_opportunities` · 14,143 rows

One canonical opportunity per opportunity_id. Use for market size and lifecycle.

| Column | ClickHouse type |
|---|---|
| `opportunity_id` | `String` |
| `primary_source_listing_id` | `Nullable(String)` |
| `primary_source_name` | `Nullable(String)` |
| `organization_key` | `Nullable(String)` |
| `location_key` | `Nullable(String)` |
| `published_date_key` | `Nullable(Int32)` |
| `deadline_date_key` | `Nullable(Int32)` |
| `first_seen_date_key` | `Nullable(Int32)` |
| `last_seen_date_key` | `Nullable(Int32)` |
| `title` | `Nullable(String)` |
| `organization` | `Nullable(String)` |
| `opportunity_type` | `Nullable(String)` |
| `location_display` | `Nullable(String)` |
| `standardized_city` | `Nullable(String)` |
| `standardized_governorate` | `Nullable(String)` |
| `standardized_country` | `Nullable(String)` |
| `country_code` | `Nullable(String)` |
| `is_online_location_label` | `Nullable(Bool)` |
| `applicant_eligibility_raw` | `Nullable(String)` |
| `experience_level` | `Nullable(String)` |
| `experience_years_min` | `Nullable(Decimal(5, 2))` |
| `experience_years_max` | `Nullable(Decimal(5, 2))` |
| `education_level` | `Nullable(String)` |
| `salary_min` | `Nullable(Decimal(14, 2))` |
| `salary_max` | `Nullable(Decimal(14, 2))` |
| `salary_midpoint` | `Nullable(Decimal(14, 2))` |
| `currency` | `Nullable(String)` |
| `salary_period` | `Nullable(String)` |
| `published_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `published_at_precision` | `Nullable(String)` |
| `deadline` | `Nullable(DateTime64(6, 'UTC'))` |
| `deadline_precision` | `Nullable(String)` |
| `is_deadline_reliable` | `Nullable(Bool)` |
| `effective_status` | `Nullable(String)` |
| `primary_effective_status` | `Nullable(String)` |
| `primary_observed_status` | `Nullable(String)` |
| `observed_effective_statuses` | `Nullable(String)` |
| `lifecycle_evaluated_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `is_active` | `Nullable(Bool)` |
| `is_expired` | `Nullable(Bool)` |
| `is_closed` | `Nullable(Bool)` |
| `is_unknown_status` | `Nullable(Bool)` |
| `has_disclosed_salary` | `Nullable(Bool)` |
| `is_multi_source` | `Nullable(Bool)` |
| `source_count` | `Nullable(Int64)` |
| `source_names` | `Nullable(String)` |
| `has_source_attribute_conflicts` | `Nullable(Bool)` |
| `work_modes` | `Nullable(String)` |
| `employment_types` | `Nullable(String)` |
| `categories` | `Nullable(String)` |
| `required_skills` | `Nullable(String)` |
| `first_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `last_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `latest_collected_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `is_operationally_eligible` | `Nullable(Bool)` |
| `is_analytics_eligible` | `Nullable(Bool)` |
| `deadline_calendar_date` | `Nullable(Date32)` |

#### `vw_fct_opportunity_sources` · 14,181 rows

One contributing listing per source_listing_id. Use for source attribution and overlap.

| Column | ClickHouse type |
|---|---|
| `source_listing_id` | `String` |
| `opportunity_id` | `Nullable(String)` |
| `source_name` | `Nullable(String)` |
| `source_opportunity_id` | `Nullable(String)` |
| `source_identity_key` | `Nullable(String)` |
| `canonical_anchor_key` | `Nullable(String)` |
| `match_method` | `Nullable(String)` |
| `is_primary_source` | `Nullable(Bool)` |
| `source_authority_rank` | `Nullable(Int32)` |
| `completeness_score` | `Nullable(Int32)` |
| `source_opportunity_type` | `Nullable(String)` |
| `observed_status` | `Nullable(String)` |
| `effective_status` | `Nullable(String)` |
| `first_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `last_seen_at` | `Nullable(DateTime64(6, 'UTC'))` |
| `content_version` | `Nullable(Int32)` |
| `last_collection_run_id` | `Nullable(String)` |

#### `vw_kpi_executive_summary` · 1 rows

One release-wide executive KPI row.

| Column | ClickHouse type |
|---|---|
| `total_canonical_opportunities` | `UInt64` |
| `active_opportunities` | `UInt64` |
| `expired_opportunities` | `UInt64` |
| `closed_opportunities` | `UInt64` |
| `unknown_status_opportunities` | `UInt64` |
| `multi_source_opportunities` | `UInt64` |
| `deduplication_overlap_rate` | `Nullable(Float64)` |
| `disclosed_salary_opportunities` | `UInt64` |
| `salary_disclosure_rate` | `Nullable(Float64)` |
| `total_accepted_source_listings` | `Nullable(UInt64)` |
| `latest_collection_timestamp_utc` | `Nullable(DateTime64(6, 'UTC'))` |
| `historical_only_active_opportunities` | `UInt64` |
