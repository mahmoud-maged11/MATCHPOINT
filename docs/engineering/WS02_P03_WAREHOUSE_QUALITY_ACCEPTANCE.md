# WS02-P03 - Warehouse Quality and Operational Acceptance

## 1. Objective and scope

Complete scoped warehouse acceptance, deterministic replay validation,
historical source retention, operational eligibility, and downstream
contract inspection.

## 2. Initial state and provenance

Accepted main baseline:
4cb01a40c4a06c3b6c8dd5da41ff90f587e9a9c0.

WS02-P02 was merged through PR22.
Phase commit:
b638f5dae33d8ab92e8710dfaf0182a10bc691b6.

Post-merge ancestry and exact 14-file parity were verified.

Historical recovery candidate:
9f7b2dcf2cd3e8b65cd13c8e987cf2e2afbc206b.

Recovered integration assets:

- dbt/integration_tests/snapshot_phase4_silver_run1.sql
- dbt/integration_tests/verify_phase4_idempotency.sql
- dbt/integration_tests/snapshot_phase5_gold_run1.sql
- dbt/integration_tests/verify_phase5_gold_idempotency.sql

Historical assets were checked against accepted main before recovery.
The isolated acceptance database was added to the explicit database
allowlist. Existing accepted transformation logic was preserved.

## 3. Architecture and contracts

Bronze -> staging -> intermediate -> Silver -> Gold.

Gold exposes 20 analytical tables to downstream consumers.
The project contains 44 dbt models and six seeds.

The operational source contract is matchpoint-operational-v2.
Collection contract version is 3.0.0; content hash version is 1.

Six active sources provide seven collection units.
Bayt and UN Volunteers remain historical sources and are not
operationally enabled.

Canonical operational eligibility requires at least one participating
source marked eligible by the supported source policy.

Lifecycle status and operational eligibility are independent attributes.
An historically active record may be operationally ineligible.

## 4. Implementation and rationale

Recovered Silver mapping and Gold model idempotency verification.

The SQL harnesses enforce explicit database authorization and
prevent accidental snapshot replacement.

Silver verification compares canonical mapping identity and
multiplicity. Gold verification compares table schema and row
multisets, excluding only lifecycle_evaluated_at from the fact
comparison because it represents the evaluation clock.

Business lifecycle attributes remain included in comparisons.

No collector policy, accepted warehouse model, seed, or production
database was changed.

## 5. Runtime environment

Windows PowerShell 5.1 and Docker isolated acceptance runtime.

Previously verified runtime versions:

- PostgreSQL 16.16.
- Python 3.12.16.
- dbt-core 1.12.7.
- dbt-postgres 1.11.0.

Transformer image: matchpoint-ws02p00-dbt:final.
Fixture image: matchpoint-ws01p03-acceptance:local.

Acceptance databases:

- mp_ws02_p03_accept
- mp_ws02_p03_eligibility

Both were created from accepted isolated warehouse databases.
The internal network, exclusive database container membership,
database identity and absence of published ports were checked.

## 6. Actual execution evidence

### Deterministic replay

Baseline: 20 listings, 20 canonical opportunities.

- Clone content parity: 49/49 tables.
- Unauthorized SQL execution rejection: 4/4.
- Silver and Gold snapshots created successfully.
- Actual dbt run: 44/44 models.
- Silver mapping idempotency: passed.
- Gold idempotency: 20/20 tables, zero differences.
- Bronze integrity: 6/6 tables.
- Accepted database preservation: 49/49 tables.
- Snapshot cleanup: passed.

### Warehouse integrity

- Bronze listings: 20.
- Silver opportunities and mappings: 20 each.
- Gold opportunities and mappings: 20 each.
- Active sources: 6.
- Active collection units: 7.
- Operationally eligible opportunities: 20.
- Active and operationally eligible opportunities: 5.
- Duplicate Gold identities: 0.
- Unmapped Bronze listings: 0.
- Orphan Gold mappings: 0.
- Retired source policy violations: 0.

### Historical eligibility acceptance

The original replay dataset contained no retired-source listings.
Therefore it could not demonstrate the negative eligibility case.

Two explicitly synthetic historical records were inserted into a
separate isolated database using a SQL transaction, the original
Opportunity model, content hash implementation and listing values
contract.

Collection run, listing history and ingestion observation lineage
were preserved. No retired collector was executed or re-enabled.

Actual results:

- Historical fixtures inserted: 2/2.
- Actual dbt transformation: 44/44.
- Targeted dbt tests: 6/6.
- Historical retention: 2/2.
- Active eligibility exclusion: 2/2.
- Source mart eligibility: 2/2.
- Bronze integrity: 6/6.
- Accepted database preservation: 49/49.

Bayt and UN Volunteers each retained one historical listing.
Both were lifecycle-active but operationally ineligible.
Each source mart retained one listing and zero active primary
or contributed opportunities.

## 7. Reproducible acceptance sequence

Use an explicitly authorized isolated PostgreSQL database.

Set matchpoint.expected_test_database to the exact authorized
database name before executing the integration SQL scripts.

1. Execute snapshot_phase4_silver_run1.sql.
2. Execute snapshot_phase5_gold_run1.sql.
3. Execute dbt run --target dev using the isolated profile.
4. Execute verify_phase4_idempotency.sql.
5. Execute verify_phase5_gold_idempotency.sql.

Historical fixture acceptance uses a separate database clone,
followed by dbt run --target dev and:

dbt test --target dev --select assert_active_source_scope assert_fct_operational_eligibility_consistent assert_gold_canonical_opportunity_parity assert_silver_opportunity_history_integrity assert_staging_preservation assert_silver_lifecycle_consistency

The previous compatible 508-test regression evidence was retained.
The full suite was not repeated during this phase.

## 8. Problems, causes and decisions

Historical idempotency scripts required compatibility recovery and
explicit authorization for the new isolated database.

The initial dataset had no retired-source records. This was a test
coverage limitation, not a confirmed transformation defect.

The production persistence interface intentionally rejects retired
sources. Synthetic historical fixtures were therefore created
through a controlled SQL transaction in a separate database,
without weakening the operational source guard.

LF/CRLF Git warnings were observed during recovery. No SQL runtime
failure resulted from those warnings.

## 9. Downstream integration

The ClickHouse loader table inventory matches all 20 Gold tables.

Airflow and loader references to collection contract 3.0.0,
hash version 1 and operational coverage were inspected.

These are static contract checks, not downstream runtime acceptance.

Before publication, downstream workstreams must verify:

- PostgreSQL to ClickHouse type and value parity.
- Atomic release publication and rollback.
- Seven-unit authoritative collection run coverage.
- Surrogate key v2 rebuild and release compatibility.
- Canonical opportunity ID continuity and saved opportunity references.
- Backend date filtering and sorting for date-only values.
- End-to-end eligibility enforcement.

## 10. Security and data integrity

No external collection was performed.
No production or previously accepted database was modified.
Credentials were not printed.
Runtime diagnostics were restricted to allowlisted evidence.
Final staged security review is required before commit.

## 11. Acceptance boundaries

Acceptance covers actual isolated replay and synthetic historical
eligibility cases, not full production-scale validation.

Positive materialized cross-source deduplication and mixed
active/retired canonical eligibility were not demonstrated by
this phase's replay dataset.

The temporary historical fixture runner was not retained as a
permanent repository test harness. The recovered idempotency SQL
scripts and existing dbt assertions are retained.

ClickHouse, Airflow, Backend and cloud operational acceptance
remain separate workstream responsibilities.

## 12. Section 21 status

| Status | Result |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED_SCOPED |
| UNIT_TEST_STATUS | PASSED_DBT_SQL_CASES |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED |
| RUNTIME_VALIDATION_STATUS | PASSED |
| LIVE_EXECUTION_STATUS | PASSED_REAL_DATA_REPLAY_AND_FIXTURES |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | PENDING |

Git delivery requires staged security review, commit, push,
compatibility verification, PR merge and post-merge verification.
