# MATCHPOINT Analytical Contract and Native Dashboard Migration Handoff

Status: Phase 2 specification and implementation handoff. This document is version controlled so the native dashboard can be implemented against an explicit analytical contract without changing the existing API or Power BI report in this phase.

## 1. Scope, evidence, and invariants

This contract covers Market Overview, Skills and Career Intelligence, Salary and Work Environment, and Students and Fresh Graduates. It is based on the completed Phase 0/1 inspection and the latest accepted downstream checkpoint in [`clickhouse/docs/final_acceptance_report.md`](../clickhouse/docs/final_acceptance_report.md). That checkpoint records the acceptance database `matchpoint_analytics_acceptance_gold_20261130`, published release `final_20261130_pointer`, twenty Gold tables, atomic pointer validation, and the reference population of 22,164 canonical opportunities. These values are parity evidence, not production thresholds or hardcoded UI metrics.

Mandatory invariants:

- Preserve all eight supported sources and Data Contract v3.0.0.
- Resolve the active release once per request or refresh, validate `status=published` and `table_count=20`, and use that release identifier for every table in the request.
- `vw_fct_opportunities` is the canonical opportunity grain: one row per canonical opportunity. `opportunity_id` is the distinct-count key.
- `vw_fct_opportunity_sources` is source-listing grain. Source-listing rows are not additive canonical opportunities.
- Category, skill, work-mode, and employment-type bridges are association grain. A bridge join must use `countDistinct(opportunity_id)` or a pre-aggregated Gold serving view; never sum bridge-joined fact rows for a canonical KPI.
- Browser data comes only from authorized backend endpoints. ClickHouse credentials, release table names, and connection details remain server-side.
- A valid zero is not the same as unknown, unreported, unavailable, or not applicable.
- No currency conversion, salary-period conversion, benchmark, estimate, or fabricated zero is permitted unless a separately approved contract adds it.

### Semantic state vocabulary

| State | Meaning | API/UI representation |
|---|---|---|
| Zero | A valid query returned a measured numeric zero with a valid scope. | Numeric `0`, with scope metadata. |
| Unknown | The source does not provide a reliable value or classification. | `null` plus `data_state=unknown`. |
| Unreported | The source explicitly lacks an optional attribute. | `null` or a contract-defined `unreported` bucket, with state metadata. |
| Unavailable | The release, endpoint, or requested computation cannot be served safely. | Error/unavailable state; never `0`. |
| Not applicable | The metric does not apply, such as median salary with no midpoint sample. | `null` plus `data_state=not_applicable`. |

## 2. Release and source contract

The authoritative serving source is the release-pinned ClickHouse Gold layer consumed by the backend. Existing ClickHouse repositories are reusable for current Insights and Data Pulse envelopes, but their current contracts do not expose the complete unified filter set or release metadata needed by the native dashboard.

| Source | Grain/use | Contract rule |
|---|---|---|
| `vw_fct_opportunities` | Canonical opportunity | All canonical counts, status, type, experience, location, salary, publication, and release-scoped opportunity metrics. |
| `vw_fct_opportunity_sources` | Accepted source listing | Source coverage and attribution only; never substitute for canonical count. |
| `vw_kpi_executive_summary` | Release-level summary | Fast unfiltered headline validation; not sufficient for every filtered query. |
| `vw_active_release_info` / `__active_release` | Release pointer | Resolve once, validate, and pin for the full response. |
| Dimensions | Labels and dates | Join only through approved keys and the same release. |
| Category, skill, work-mode, employment bridges | Associations | Use distinct canonical keys or pre-aggregated marts. |
| Gold analytical marts/views | Grouped responses | Required where direct bridge joins could inflate counts. |

The eight preserved sources are `itida`, `nti`, `un_volunteers`, `devpost`, `wuzzuf`, `forasna`, `bayt`, and `egyincs`. No Phase 2 document authorizes recollection or source-schema changes.

## 3. Metric inventory

`Existing API` identifies reusable current coverage. `Required extension` is a later implementation requirement and is not implemented in this worktree.

### 3.1 Market Overview

| ID / metric | Business meaning; exact calculation and grain | Source; numerator/denominator | Filters and missing data | Deduplication, currency, period, release | Existing API | Required extension and acceptance |
|---|---|---|---|---|---|---|
| MKT-001 Total opportunities | `count(*)` at canonical opportunity grain. | `vw_fct_opportunities`; no denominator. | All unified filters; valid empty result is zero. | No bridge join; pinned release. Currency/period N/A. | Existing `GET /api/v1/insights/overview` unfiltered count. | Accepted reference query returns 22,164; recompute at runtime, never hardcode. |
| MKT-002 Active opportunities | `count(*) where is_active=true`. | Canonical fact; no denominator. | Same filters; status explicit. | Canonical rows only. | Existing overview coverage. | Must equal direct canonical query, not source-listing count. |
| MKT-003 Active opportunity rate | `active_count / total_count`. | MKT-002 / MKT-001. | `null` when denominator is zero/unavailable. | Same scope and release. | Existing DAX and ClickHouse overview calculation. | Accepted reference is 12,868 / 22,164 = 58.06%; zero denominator is `not_applicable`. |
| MKT-004 Multi-source opportunities | `count(*) where is_multi_source=true`. | Canonical fact; no denominator. | Unified filters. | Canonical rows only; no source-listing or bridge inflation. | Existing measure/repository coverage. | Accepted reference is 38; visual placement remains an inventory/documentation reconciliation item. |
| MKT-005 Multi-source rate | `multi_source_count / total_count`. | MKT-004 / MKT-001. | `null` for zero/unavailable denominator. | Same scope/release. | Measure exists; filtered field is not a documented current API contract. | Return denominator and verify numerically at runtime. |
| MKT-006 Salary disclosure count/rate | Count `has_disclosed_salary=true`; rate divided by canonical total. | Canonical fact; denominator MKT-001. | Missing salary is not zero salary. | Currency/period only when salary-grouped. | Existing overview coverage. | Accepted reference count is 2,019 and rate 9.11%; include sample/state metadata. |
| MKT-007 Type and experience mix | Group canonical opportunities by the selected field and count rows. | Canonical fact; group counts. | Missing classifications remain explicit state. | No bridge summation; same release. | Existing `by_type` and `by_experience`. | Group totals reconcile to filtered population under the declared missing-bucket policy. |
| MKT-008 Publication trend | Group reliable publication dates and count canonical opportunities per period. | Date field/mart; count per bucket. | Unreliable/missing dates excluded and reported; inclusive UTC range. | No bridge/source-listing inflation. | Existing trends endpoint supports `days`, not full filter contract. | Same release and filters produce repeatable buckets. |
| MKT-009 Category demand | Count distinct canonical opportunities associated with each category. | Category bridge/dimension or demand mart. | Category values OR within field; rows are not additive to total. | `countDistinct(opportunity_id)`. | Existing categories endpoint is partial reuse. | One multi-category opportunity contributes once per category and once to total. |
| MKT-010 Location demand | Count canonical opportunities by approved location key. | Location dimension plus fact/mart. | Unknown/unreported location remains visible where applicable. | One canonical count per group; same release. | Existing locations endpoint. | Response declares bucket policy before consumers sum groups. |
| MKT-011 Source coverage | Separate primary-source canonical attribution from source-listing coverage. | Fact primary source plus source fact. | `source_scope=primary` or `contributing`; missing is unknown. | Contributing listing rows never add to canonical total. | Existing sources endpoint. | Labels and metadata prevent interchange of the two counts. |
| MKT-012 Freshness/release | Show release id, publication time, generated time, and available freshness. | Active pointer and Data Pulse metadata. | Missing metadata is unavailable, not a fabricated timestamp. | Every visual response carries one release id. | Data Pulse has freshness/source data but lacks release id. | Add allowlisted release/freshness metadata and stale state. |

### 3.2 Skills and Career Intelligence

| ID / metric | Business meaning; exact calculation and grain | Source; numerator/denominator | Filters and missing data | Deduplication, currency, period, release | Existing API | Required extension and acceptance |
|---|---|---|---|---|---|---|
| SKL-001 Total unique skills | Distinct normalized skill keys in the selected scope. | Skills dimension/skill mart; no denominator. | Valid empty scope is zero; no invented labels. | Distinct key; pinned release. | Existing skills endpoint is top-N, not a contract-level unique count. | Match a distinct-key query, not bridge-row count. |
| SKL-002 Skill demand ranking | Count distinct canonical opportunities requiring each skill. | Skill bridge plus fact/mart. | Full opportunity-side filters apply. | `countDistinct(opportunity_id)` per skill. | Existing skills endpoint supports category and limit. | Multi-skill opportunity counts once per skill row and once in total. |
| SKL-003 Skill share | Skill count divided by filtered canonical total. | SKL-002 / MKT-001. | `null` for zero/unavailable denominator. | Shares non-additive across skills. | Not a documented current API field. | Return denominator and `non_additive=true`. |
| SKL-004 Category-skill matrix | Distinct canonical count for each category/skill pair. | Both bridges plus fact/matrix mart. | OR within field, AND across fields. | Distinct canonical key across both bridges. | Current separate endpoints cannot guarantee this. | Fixture with two categories/two skills yields four cells but total one. |
| SKL-005 Skill demand by experience | Skill demand grouped by experience class. | Skill bridge plus fact. | Unknown experience explicit; no silent loss. | Distinct canonical count per group. | Existing overview experience only. | Include group counts and scope metadata. |
| SKL-006 Skill salary signal | Median midpoint and sample count by skill, currency, and period. | Skill bridge plus salary fields. | One currency/period per series; no conversion. | Distinct IDs; median uses non-null midpoint sample. | No complete current endpoint. | Absent midpoint sample is `not_applicable`, not zero. |

### 3.3 Salary and Work Environment

| ID / metric | Business meaning; exact calculation and grain | Source; numerator/denominator | Filters and missing data | Deduplication, currency, period, release | Existing API | Required extension and acceptance |
|---|---|---|---|---|---|---|
| SAL-001 Disclosure rate | Disclosed canonical opportunities divided by canonical total. | Fact flag; disclosed / total. | Missing salary is missing, not zero. | Canonical count; same release. | Existing overview coverage. | Reconcile count and rate against the validated dataset. |
| SAL-002 Salary sample count | Count non-null numeric `salary_midpoint` values in one group/currency/period. | Fact midpoint; no denominator. | Single series requires currency and period. | Distinct opportunity rows; no mixing. | Power BI card lacks complete sample semantics. | Return midpoint sample and disclosed-field count separately. |
| SAL-003 Median disclosed salary | Median of non-null `salary_midpoint` values at one group/currency/period. | Fact midpoint. | No midpoint sample returns `null`, `not_applicable`. | No conversion; one currency and period. | Existing DAX measure; no complete backend endpoint. | Mixed currency/period is rejected or separated, never combined. |
| SAL-004 Category benchmark | Median and sample count grouped by category/currency/period. | Category bridge/fact or salary-category mart. | Missing category explicit; small samples state `insufficient_sample` under an approved threshold. | Distinct canonical IDs; no bridge inflation. | No complete current endpoint. | No suppression, estimate, or fabricated benchmark. |
| SAL-005 Experience benchmark | Median and sample count grouped by experience/currency/period. | Fact or experience salary mart. | Unknown experience separate; no implicit junior mapping. | Distinct canonical IDs; one currency/period. | No complete current endpoint. | Missing midpoint is `not_applicable`; disclosed-only sample remains separate. |
| SAL-006 Work-mode distribution | Count canonical opportunities by work mode. | Work-mode bridge/mart. | Unreported explicit; multi-mode rows may occur in multiple groups. | Distinct IDs; groups non-additive when multi-valued. | Existing work-mode coverage. | Declare `multi_valued_dimension=true`. |
| SAL-007 Employment-type distribution | Count canonical opportunities by employment type. | Employment bridge/mart. | Same multi-value and missing-state rules. | Distinct IDs; pinned release. | Existing work-mode endpoint includes employment. | Validate with bridge-safe query and explicit unreported values. |

### 3.4 Students and Fresh Graduates

This is a filtered analytical view, not a new fact table. Its default experience scope must be explicit in response metadata; the UI must show it.

| ID / metric | Business meaning; exact calculation and grain | Source; numerator/denominator | Filters and missing data | Deduplication, currency, period, release | Existing API | Required extension and acceptance |
|---|---|---|---|---|---|---|
| STU-001 Student-scope opportunities | Count canonical opportunities matching explicit student/fresh-graduate experience values. | Fact experience; no denominator. | Experience scope required in metadata; other filters apply. | Canonical count; same release. | Existing overview category filter is insufficient. | Echo exact experience values; no hidden default. |
| STU-002 Student skill demand | Count distinct student-scope opportunities by skill. | Skill bridge plus fact. | Same filters; unknown skill remains unknown. | Distinct IDs; no bridge inflation. | Existing skills endpoint needs full filter extension. | Repeated skill rows count once. |
| STU-003 Student category/location demand | Count canonical student-scope opportunities by category/location. | Dimensions plus fact/marts. | OR within field, AND across; unreported explicit. | Distinct IDs; no cross-join multiplication. | Existing category/location routes are partial. | Match direct fact query for same release. |
| STU-004 Upcoming opportunity signal | Count reliable deadlines in an explicit future window. | Fact deadline/mart. | Missing/unreliable deadlines excluded and counted in metadata. | Canonical rows; UTC inclusive boundaries. | No documented current endpoint. | Valid empty window is zero; missing deadlines are not zero upcoming. |
| STU-005 Student salary signal | Median, disclosure count, and midpoint sample in student scope. | Fact salary plus experience. | Currency/period required for one series; no estimate. | Distinct IDs; non-null midpoint only for median. | No complete current endpoint. | No midpoint is `not_applicable`. |
| STU-006 Student work environment | Work-mode and employment distributions in student scope. | Bridges/marts plus fact. | Explicit unreported and multi-value semantics. | Distinct IDs; non-additive declaration. | Existing work-mode route is partial. | Filtering student scope cannot broaden population. |

## 4. Unified analytics filter contract

All new or extended analytics responses use the same logical filter object. Existing routes and envelopes remain compatible; optional filters and metadata must not break current clients.

| Filter | Exact semantics | Validation/default |
|---|---|---|
| `category` | One or more approved keys; OR within field. | Absent means all; unknown keys are rejected or explicitly unknown, never remapped. |
| `opportunity_type` | Exact type values; OR within field. | Enum-validated; absent means all. |
| `experience` | Exact experience classes; OR within field. | No implicit student/junior equivalence. |
| `work_mode` | Work-mode values; OR within field. | Bridge-safe distinct canonical filtering. |
| `employment_type` | Employment values; OR within field. | Bridge-safe distinct canonical filtering. |
| `location` | Approved location keys; OR within field. | Keys, not display labels, are query values. |
| `source` | Source keys; OR within field. | Must echo `source_scope=primary` or `contributing`; canonical default is primary. |
| `published_from`, `published_to` | Inclusive ISO-8601 UTC range. | Parse and range-limit; unreliable dates are excluded and reported. |
| `salary_currency` | Serving currency codes. | One currency for one salary series; no conversion. |
| `salary_period` | Exact serving periods. | One period for one salary series; no conversion. |
| `status_scope` | `all`, `active`, or another approved status. | Default `all` for population KPIs; active charts request `active` and echo it. |
| `limit`, `offset` | Bounded result controls. | Server-enforced maximum; no unbounded bridge output. |

Combination and response rules:

- Filters are AND across fields and OR within a field.
- Category, skill, work-mode, and employment filters apply to canonical IDs before grouping. Direct bridge cross-products are prohibited.
- Salary metrics require one currency and period per series, or return separately labeled series for every combination. They never aggregate incompatible currencies or periods.
- Empty arrays are invalid; omitted filters mean all. Repeated query parameters normalize to the same JSON array and cache key.
- Invalid enums, dates, ranges, limits, or incompatible salary selections return structured 400 responses with allowlisted codes and field names. Raw exceptions are never returned.
- Every response includes allowlisted `contract_version`, `release_id`, `release_published_at` when available, `generated_at`, `freshness_state`, normalized `filters`, `status_scope`, `source_scope` when relevant, salary currency/period when relevant, `data_state`, sample/exclusion counts, and `non_additive_dimensions`.
- Metadata never includes connection strings, private hostnames/URLs, internal SQL, unapproved identifiers, raw exceptions, or diagnostic payloads.

## 5. Salary analytical correctness

- `salary_midpoint` is the sole median input. The API does not derive a midpoint from one bound at request time.
- `disclosed_field_count` (at least one disclosed bound) and `midpoint_sample_count` (non-null numeric midpoint) are separate.
- Median, benchmark, and samples are always partitioned by currency and salary period.
- Category and experience benchmarks are grouped aggregates, not estimates. Small samples return an explicit `insufficient_sample` state under an approved threshold.
- Null salary remains null. Missing salary is not zero and is excluded from numeric median.
- Invalid or mixed currency/period requests fail closed. No FX or annualization/monthly conversion is introduced.
- Tooltips show currency, period, midpoint sample count, and disclosure count.

## 6. Power BI remediation and standalone governance

The PBIP remains a standalone deliverable. The confirmed corrections are:

- The semantic model is not an aggregate-only security boundary. Power Query removes raw scraped text, direct URLs, raw errors, and several raw arrays, but retained fields include row-level identifiers, titles, organization/location, eligibility, salary/status, source identity, and association keys. Summarized export settings and hidden fields do not make those retained fields safe for public exposure.
- The multi-source measure is calculated from the canonical fact using `is_multi_source=true`. The tracked visual inventory is authoritative for placement; documentation must not imply that a visible Market Overview card exists unless the inventory proves it. Any placement must use the canonical fact, not bridge/source-listing rows.
- Before refresh, resolve and validate the active pointer, require `status=published` and twenty Gold tables, and bind the whole refresh to one release. The latest downstream checkpoint is `final_20261130_pointer`; the historical `pbi_acceptance_20261130` values remain reference evidence only.
- Live Power BI connectivity was not exercised in the accepted downstream checkpoint and remains runtime verification, not proof of failure or success.
- Public publication remains disabled. No Power BI licensing, embedding, authentication, or public sharing is a website dependency.
- Removing retained identifiers or descriptions is not automatic: classify legitimate standalone use first. Public API exposure is governed separately by approved DTOs.

## 7. Backend integration requirements (no backend changes in this phase)

Existing Insights and Data Pulse routes/envelopes are reusable. Current ClickHouse coverage is partial: overview, skills, organizations, categories, locations, trends, work modes/employment, sources, and freshness exist, but most routes lack the unified filters and Data Pulse lacks release id. Opportunity search/detail/source routes are row-level product endpoints, not aggregate endpoints.

Later approved backend work must:

1. Extend existing Insights routes with unified filters and release/freshness metadata, or add a versioned analytics route without breaking existing clients.
2. Add filtered bridge-safe skill/category/location/work-mode/employment and student-scope responses.
3. Add salary grouped responses with currency, period, disclosure count, midpoint sample count, median, and data states.
4. Resolve the active release once, validate the release consumer contract, and pass the pinned release to every repository query. Do not duplicate or weaken existing safeguards.
5. Use pre-aggregated Gold views/marts for expensive bridge-heavy charts; bound limits/date ranges/cardinality and instrument latency without emitting secrets or raw SQL.
6. Classify row-level search/detail/source fields by legitimate product need. Public descriptions and source links can be necessary for discovery; they must not be copied into analytical aggregates, and identifiers/raw text must not be exposed merely because Power BI retains them.
7. Preserve DTO compatibility and return structured allowlisted validation errors.

Illustrative response shape (values are runtime data, not fixtures):

```json
{
  "data": { "groups": [{ "key": "software", "label": "Software", "count": 120, "median": 25000, "disclosed_field_count": 34, "midpoint_sample_count": 29, "data_state": "available" }] },
  "meta": { "contract_version": "analytics-1", "release_id": "final_20261130_pointer", "freshness_state": "fresh", "filters": {}, "currency": "EGP", "salary_period": "monthly", "non_additive_dimensions": ["category"], "data_state": "available" }
}
```

## 8. Native dashboard functional specification

Use one `/analytics` navigation entry with four focused sections: Overview, Skills & Career, Salary & Work Environment, and Students & Fresh Graduates. Preserve MATCHPOINT identity and typography tokens; do not introduce a generic administration shell. Each section shares a filter bar, release/freshness strip, metric explanation affordance, and content area.

### Market Overview

KPI cards: total, active, active rate, multi-source, and salary disclosure. Charts: reliable publication trend, type/experience mix, category demand, location demand, and separately labeled source coverage. Every chart states status scope and additive/non-additive behavior.

### Skills and Career Intelligence

Show unique skills, ranked skill demand, skill share with denominator, category-skill matrix, experience breakdown, and optional skill salary signal only when currency/period/sample metadata exist. Provide an accessible ranked bar chart plus keyboard-navigable matrix/table fallback.

### Salary and Work Environment

Show disclosure count/rate, median salary, sample counts, category/experience benchmarks, work-mode distribution, and employment-type distribution. Currency and period are visible in cards, axes, legends, and tooltips. Invalid salary combinations show validation and retain the last valid response; they do not zero the chart.

### Students and Fresh Graduates

Show the explicit experience scope, opportunity count, skill demand, category/location demand, upcoming reliable deadlines, student salary signal, and work-environment distributions. Display scope so the page cannot be mistaken for all-market analysis.

### Shared interaction and state requirements

- Shared filters use the unified contract; changing a filter updates compatible visuals and shows normalized selections.
- Loading preserves the previous valid response while announcing the update.
- Empty state explains that no records match and provides reset.
- Error/unavailable state names the analytical service/release issue without raw exceptions or internal URLs.
- Stale state shows release id, freshness timestamp, and a stale badge; stale data is never silently current.
- Tooltips define metric, grain, denominator/sample count, currency/period, and non-additive behavior.
- Charts require accessible titles, text summaries/table alternatives, keyboard-reachable controls, visible focus, non-color-only encoding, and sufficient contrast.
- Responsive cards reflow four-to-two-to-one columns; charts keep readable labels and a table/list view; filters become a keyboard-accessible drawer.
- No paid chart library, Power BI embedding, hardcoded demo metric, direct ClickHouse request, or cloud provisioning.

## 9. Parity, tests, and acceptance

### Static verification

- Report pages, tracked visual inventory, TMDL measures, Power Query removal lists, route/DTO inventory, release contract documentation, and this contract must agree.
- All eight sources and Data Contract v3.0.0 remain unchanged.
- Backend/frontend implementation files remain unchanged in this phase.
- Public analytical DTO requirements exclude identifiers, raw scraped text, internal errors, connection details, and unapproved source data.
- Changed PowerShell is validated with the appropriate PowerShell parser and changed Bash with `bash -n`; scan output contains only allowlisted metadata.

### Runtime verification still required

Against a validated dataset and pinned published release, test:

1. Canonical total, active total/rate, multi-source count/rate, and disclosed count/rate.
2. Every unified filter individually and in compatible combinations against direct release-pinned queries.
3. Category, skill, work-mode, and employment bridge duplicate prevention.
4. Salary grouping by currency/period, midpoint median, disclosure versus midpoint samples, nulls, and insufficient samples.
5. Pointer switching/rollback and no cross-release response.
6. Public-field restrictions: aggregate endpoints return no row identifiers, raw descriptions, private URLs, credentials, or raw exceptions.
7. Stale, unavailable, empty, and invalid-filter behavior.

Historical counts are comparison evidence only. Acceptance asserts analytical relationships and parity against the selected validated dataset, not a permanently hardcoded population threshold.

## 10. Prioritized implementation sequence

1. Approve this contract and public-field classification.
2. Add server-side filter normalization, release metadata, and bridge-safe aggregate paths while preserving envelopes.
3. Add salary grouped DTOs and currency/period/sample tests.
4. Add student-scope responses and full compatible filter combinations.
5. Build the native frontend against authorized endpoints with real production data.
6. Run parity, security, accessibility, and performance verification against a pinned release.
7. Reconcile Power BI refresh against the same release contract without enabling public publication.

No step authorizes database mutation, active-release mutation, backend/frontend edits in this worktree, Power BI publication, cloud provisioning, commit, push, merge, or live release.
