# WS02-P02: Gold Modeling and Analytical Marts

## 1. Objective and scope

Complete the Gold analytical layer for MATCHPOINT Live Beta.
Preserve accepted Bronze and Silver contracts, canonical identity,
operational eligibility, historical source retention and grant support.

Production publication, backend date-filter compatibility and cloud
deployment remain separate downstream acceptance gates.

## 2. Initial state and provenance

- Accepted base: 81bd05272555025ab969d152f5b06f0de0bc02ce.
- Branch: feature/ws02-p02-gold-analytical-marts.
- Historical candidate: 9f7b2dcf2cd3e8b65cd13c8e987cf2e2afbc206b.
- Common ancestor: bf07e40083da9d3ce38d33b9b08d9807f1d58df3.

WS02-P01 had accepted the Bronze/Silver transformation chain.
Historical Gold implementations were recovered through three-way
compatibility analysis rather than wholesale branch replacement.

## 3. Implementation and rationale

- Gold publication and deadline keys derive from reliable Silver
  calendar dates instead of timestamp-only expressions.
- Date dimensions incorporate observed Silver calendar dates.
- Category and skill bridges use canonical dimension labels.
- Employment and work-mode bridges guard JSON array expansion.
- Generic dbt test arguments use compatible nested syntax.
- Gold date parity, bridge preservation, measures and lifecycle
  consistency are covered by SQL tests.
- Accepted operational eligibility, source flags and grant
  opportunity support remain intact.
- Existing analytical marts and active-eligibility filters are preserved.

## 4. Architecture and data flow

Bronze source listings
  -> staging and intermediate normalization
  -> Silver canonical opportunities and source mappings
  -> Gold dimensions, facts and bridges
  -> analytical marts
  -> downstream ClickHouse publication and serving consumers.

Date-only evidence retains NULL timestamps while producing reliable
calendar dates and analytical date keys.

Invalid and relative evidence must not create fabricated date keys.

## 5. Verified runtime

- Windows PowerShell 5.1.
- PostgreSQL 16.16.
- Python 3.12.16.
- dbt-core 1.12.7.
- dbt-postgres 1.11.0.
- dbt image: matchpoint-ws02p00-dbt:final.
- Persistence image: matchpoint-ws01p03-acceptance:local.
- Internal Docker network with no published PostgreSQL ports.
- dbt target dev, two threads, JIT disabled.
- Repository mounted read-only during runtime acceptance.

## 6. Problems, causes and solutions

### Historical compatibility

A three-way merge conflicted in Gold schema metadata because main
contained independent source eligibility and grant contract changes.

Manual reconciliation preserved accepted main behavior while recovering
compatible historical date semantics and test improvements.

### Date semantics

Timestamp-only keys could lose reliable date-only evidence because
the timestamp is intentionally NULL for date-only precision.

Gold keys now derive from reliable calendar dates.

### Bridge robustness

JSON array expansion required protection against non-array values.
Canonical labels also required alignment with Silver dimensions.

### Acceptance harness issues

The initial network membership guard counted a blank template output
line. Filtering empty lines resolved the false rejection.

A PowerShell-to-shell heredoc termination issue produced a trailing
Python NameError after successful dbt execution. Recorded dbt results
remained successful and were independently verified.

A subsequent Python -c invocation lost quotation marks through
PowerShell 5.1 native argument handling. A temporary UTF-8 Python
script mounted read-only resolved the transport problem.

An overly narrow documentation reconciliation pattern rejected
the previous phase's delivery sentence before writing files.
The pattern was corrected against the inspected document.

These harness issues are distinct from transformation failures.

## 7. Actual baseline acceptance

The isolated mp_ws02_p02_accept database was cloned from the
accepted WS02-P01 warehouse.

- dbt parse: exit 0.
- Models discovered: 44.
- Seeds discovered: 6.
- Gold models executed: 20/20.
- dbt tests passed: 508/508.
- Bronze and Silver content parity: passed across 29 tables.
- Bronze listings: 16.
- Canonical opportunities: 16.
- Gold opportunity-source mappings: 16.
- Operationally eligible opportunities: 16.
- Active eligible opportunities: 5.
- Date-key mismatches: 0.
- Orphan date keys: 0.

The baseline included 14 previously collected real listings and
two synthetic acceptance listings.

No positive date-only rows existed in this baseline.
Separate fixture execution was required for operational acceptance.

## 8. Date fixture acceptance

Created mp_ws02_p02_dates as an isolated clone of the accepted
P02 database.

Four synthetic opportunities were persisted through the actual
Opportunity model and bronze.persist_collection interface.

No direct SQL modification of accepted source listings was used.

| Case | Published key | Deadline key | Timestamps |
| --- | --- | --- | --- |
| Valid date-only | 20261201 | 20270115 | NULL |
| Leap-day date-only | 20240229 | 20280229 | NULL |
| Invalid date-only | NULL | NULL | NULL |
| Relative date | NULL | NULL | NULL |

Actual results:

- Model construction: 4/4.
- Bronze persistence: 4/4.
- Fixture Bronze listings: 20.
- Actual dbt transformation: 44/44 models.
- Targeted dbt tests: 4/4.
- Explicit date-key verification: 4/4.
- Fixture Bronze integrity: passed.
- Accepted warehouse integrity: passed across 49 tables.

Targeted tests:

- assert_gold_date_semantic_parity
- assert_canonical_date_bundle_integrity
- assert_listing_date_lifecycle_semantics
- assert_gold_bridge_preservation

## 9. Gold baseline inventory

| Relation | Rows |
| --- | ---: |
| bridge_opportunity_categories | 28 |
| bridge_opportunity_employment_types | 6 |
| bridge_opportunity_skills | 33 |
| bridge_opportunity_work_modes | 6 |
| dim_categories | 25 |
| dim_dates | 4360 |
| dim_locations | 8 |
| dim_organizations | 10 |
| dim_skills | 33 |
| dim_sources | 8 |
| fct_collection_runs | 23 |
| fct_opportunities | 16 |
| fct_opportunity_sources | 16 |

Seven analytical marts were also materialized successfully.

## 10. Reproduction

Use the verified dbt image, an isolated PostgreSQL database,
a temporary dev profile and a read-only repository mount.

Baseline commands:

    dbt parse --target dev
    dbt run --target dev --select path:models/gold
    dbt test --target dev

For date fixture acceptance, clone the accepted database into
a separate authorized target.

Persist four distinct Wuzzuf job fixtures with source IDs
ws02p02-date-valid, ws02p02-date-leap, ws02p02-date-invalid
and ws02p02-date-relative.

Use the Opportunity model, unique fixture URLs under example.invalid,
NULL publication and deadline timestamps, and raw date evidence:

- valid: 2026-12-01 / 2027-01-15, date_only.
- leap: 2024-02-29 / 2028-02-29, date_only.
- invalid: 2025-02-29 / 2027-04-31, date_only.
- relative: Yesterday / Next week, relative.

Persist with bronze.persist_collection, source wuzzuf, scope default,
mode api, strategy bounded, status completed and a fresh run UUID.

Then execute:

    dbt run --target dev
    dbt test --target dev --select assert_gold_date_semantic_parity assert_canonical_date_bundle_integrity assert_listing_date_lifecycle_semantics assert_gold_bridge_preservation

Verify fixture source mappings and Gold date keys with read-only SQL.
Compare sorted row-content fingerprints before and after execution.

These instructions describe the recorded manual acceptance.
A standalone automated fixture runner was not committed.

## 11. Security and data integrity

- Database and network identity guards passed.
- No production database writes.
- No new external source collection.
- No credentials printed in acceptance output.
- Runtime credentials injected through process environment.
- Temporary runtime profiles and scripts were isolated.
- Accepted Bronze, Silver and Gold table contents were preserved.
- Fixture writes were restricted to the isolated fixture database.
- Staged source security review is required before commit.

## 12. Limitations and downstream dependencies

- Live execution means actual isolated warehouse transformation,
  historical real-data replay and synthetic fixture execution.
  Fresh external scraping is outside the phase scope.
- Native dbt unit tests were not separately executed. SQL case tests
  and integration tests provide applicable scoped evidence.
- Production-scale performance and publication parity are not certified.
- Backend date filters and ordering currently depend on timestamps.
  Date-only opportunities may be excluded from timestamp filters or
  ordered by first-seen time. Resolve this in the backend workstream.
- Derived surrogate-key changes inherited from P01 require downstream
  release compatibility and saved-identity reconciliation.
- ClickHouse publication, Airflow orchestration and application
  acceptance remain independent downstream gates.

## 13. Section 21 acceptance

| Status | Result |
| --- | --- |
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_DBT_SQL_CASES |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED |
| RUNTIME_VALIDATION_STATUS | PASSED |
| LIVE_EXECUTION_STATUS | PASSED_REAL_DATA_REPLAY_AND_FIXTURES |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | PENDING |

## 14. Delivery and handoff

Git delivery remains pending until staged security review, commit,
push, compatibility verification, PR merge and post-merge verification.

Next phase: WS02-P03, Data Quality, Active Eligibility and Warehouse
Acceptance. Reuse accepted evidence and validate only remaining
warehouse-level integration and operational requirements.
