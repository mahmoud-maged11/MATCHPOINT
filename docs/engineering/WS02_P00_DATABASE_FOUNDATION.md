# WS02-P00: Database Architecture, Migrations and Security

## Scope

Establish the PostgreSQL warehouse foundation for MATCHPOINT Live Beta.
WS02 is consolidated into four phases:

- P00: Database Architecture, Migrations and Security.
- P01: Bronze and Silver Integration.
- P02: Gold Modeling and Analytical Marts.
- P03: Data Quality, Active Eligibility and Warehouse Acceptance.

## Initial state and provenance

Base main: 2cb9a1c0f65c5f1291bdd539e9f57a58b5c8e392.

Eight migrations and 44 dbt models already existed.
Historical migration improvements were recovered from
9f7b2dcf2cd3e8b65cd13c8e987cf2e2afbc206b.

Historical identity and date precision migrations were renumbered
to 009 and 010 to preserve the accepted grant migration 008.
Existing accepted collector contracts were retained.

## Implementation

- PostgreSQL Bronze, Silver and Gold schema foundation.
- Ten ordered warehouse migrations.
- Source identifier length and boundary whitespace constraints.
- Published date and deadline precision consistency constraints.
- Collector validation aligned with database constraints.
- Migration registry guards for known 008-010 schema mismatches.
- Separate ingestion, transformation and serving group roles.
- Transformation ownership and Gold serving default privileges.
- Pinned dbt dependencies and Git installation in the Dockerfile.

## Architecture

Collectors -> PostgreSQL Bronze -> dbt Silver -> dbt Gold
-> ClickHouse publication and downstream consumption.

Ingestion writes Bronze. Transformation reads Bronze and owns
Silver and Gold objects. Serving reads Gold.

## Verified technologies

- PostgreSQL 16.16.
- Python 3.12.16.
- dbt-core 1.12.7.
- dbt-postgres 1.11.0.
- Git 2.47.3 in the derived acceptance image.
- Docker isolated internal network.

## Problems and resolutions

Historical migration numbering conflicted with current migration 008.
Recovered migrations were renumbered and registry checks added.

Collector validation previously allowed values inconsistent with
the recovered database constraints. Validation was aligned.

The initial dbt runtime lacked Git. Rebuilding the entire image
caused repeated slow dependency downloads. The existing image was
retained and a Git-only derivative built successfully.

A dbt debug output-string assertion incorrectly reported failure
despite exit code zero. Subsequent actual seed, run and test
execution established operational acceptance.

## Actual validation evidence

- Initial migration bootstrap: 8 applied, then 8 skipped.
- Upgrade: 2 applied, then 10 skipped.
- Database constraint scenarios: 19 passed.
- Focused collector tests: 57 passed.
- Full regression: 1025 tests and 11 subtests passed.
- Actual Bronze persistence: 14 scenarios passed.
- Database privilege scenarios: 22 passed.
- Historical compatibility: two isolated databases with 16
  listings each, zero violations of the four recovered constraints.
- Registry guard: valid registry and four missing-constraint
  rejection scenarios passed.
- Legacy migration 008 collision rejected.
- Final bootstrap exit 0; all 10 migrations skipped.
- Registry timestamps unchanged.

Actual limited-role dbt execution:

| Stage | Passed | Errors | Warnings | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Seed | 6 | 0 | 0 | 0 |
| Run | 44 | 0 | 0 | 0 |
| Test | 474 | 0 | 0 | 0 |

Gold tables: 20.
Unexpected table owners: 0.
Missing Gold serving grants: 0.
Bronze listings before and after: 0.
Temporary login cleanup: passed.

## Reproduction

Use the isolated PostgreSQL acceptance environment and
the verified dbt dependency versions.

Apply database migrations using warehouse_bootstrap.py.
Apply database/warehouse_privileges.sql as the authorized owner.
Provision a temporary non-superuser transformation login.
Configure the dbt PostgreSQL profile with
role: matchpoint_transformation.

Execute dbt debug, dbt seed, dbt run and dbt test.
Verify model ownership and serving grants through PostgreSQL catalogs.
Use transactions and savepoints for negative constraint scenarios.

## Security and data integrity

Acceptance used isolated databases and an internal Docker network.
Temporary credentials were not printed.
Temporary logins were removed.
Negative migration tests were rolled back.
Historical databases and accepted releases were not modified.

## Limitations and handoff

The limited-role dbt run used empty Bronze tables.
Real-data transformation acceptance belongs to P01.

The Git-only derived image passed runtime acceptance.
The final Dockerfile build passed using cached Python dependencies. Runtime version checks and pip check passed.

Production login provisioning and orchestration role wiring remain
deployment requirements. The privilege policy is not a complete
cluster-wide access isolation or existing-grant revocation system.

Registry guards detect known schema mismatches, not arbitrary
migration checksum drift. Historical reconciliation is manual.

## Section 21 status

| Status | Result |
| --- | --- |
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED_SCOPED |
| UNIT_TEST_STATUS | PASSED |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED |
| RUNTIME_VALIDATION_STATUS | PASSED_FINAL_IMAGE |
| LIVE_EXECUTION_STATUS | PASSED_ISOLATED |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | MERGED_PR_20 |

Live execution here means actual PostgreSQL and dbt execution,
not external scraping. External collection is outside P00 scope.

## Final build and security review

Final Dockerfile build: passed.
Python dependency cache reused.
Runtime dependency verification: passed.
Targeted secret-pattern scan: zero candidates.
Git delivery verified: PR20 merged; main 9448f62f80d6d6892beb68f319a2f0deceebaf0e.
