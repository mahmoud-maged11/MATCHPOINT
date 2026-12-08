# WS02-P01 - Bronze and Silver Integration

## Objective and scope

Recover and integrate the existing warehouse transformation logic
while preserving accepted Bronze contracts and current MAIN compatibility.
Gold execution is included for dependency compatibility, not final Gold
or publication acceptance.

## Provenance

- Base MAIN: 9448f62f80d6d6892beb68f319a2f0deceebaf0e.
- Historical reference: 9f7b2dcf2cd3e8b65cd13c8e987cf2e2afbc206b.
- Branch: feature/ws02-p01-bronze-silver-integration.
- Three-way comparison performed before historical recovery.
- 60 dbt files changed before documentation.
- 26 historical test files recovered.

## Implementation and rationale

- Restored staging identity and raw evidence preservation.
- Restored normalization, source reference extraction and matching.
- Restored canonical clustering and conflict-aware attribute selection.
- Restored reliable calendar date and temporal matching semantics.
- Replaced ambiguous surrogate-key serialization with versioned JSONB
  serialization and SHA256.
- Preserved current grant support in staging and Silver schemas.
- Recovered 51 additional organization aliases.
- Preserved current active-source seeds, Bronze migrations, collectors,
  Gold models and dependency requirements.

## Architecture

Bronze -> Staging -> Intermediate normalization and matching ->
Silver canonical opportunities and source mappings -> Gold analytical models.

Bronze identity and content hashes remain unchanged.
Derived surrogate keys may differ from earlier analytical releases.

## Runtime and tools

- Windows PowerShell 5.1.
- PostgreSQL 16.16.
- Python 3.12.16.
- dbt Core 1.12.7.
- dbt Postgres 1.11.0.
- Reused accepted image: matchpoint-ws02p00-dbt:final.
- Isolated acceptance database: mp_ws02_p01_accept.
- Read-only source-code mount and internal Docker network.

## Problems and resolutions

1. Initial dbt parse failed because required profile variables were absent.
2. Automatic placeholder generation supplied an unsuitable target.
   Explicit dev target and controlled profile variables resolved parsing.
3. Historical database cloning preserved the schema but not migration
   registry history. Bootstrap stopped after recording migration 001.
4. Compared 96 columns, 78 constraints and 23 indexes against the
   accepted P00 reference. The four missing constraints corresponded
   exactly to migrations 009 and 010.
5. Reconciled registry entries 002-008 only in the isolated clone,
   then executed the normal bootstrap successfully.
6. Two URL userinfo security candidates were replaced with explicitly
   synthetic fixture credentials. Both affected tests passed afterward.

No accepted source database was modified or deleted.

## Reproduction and execution

Use the accepted dbt image with the current repository mounted read-only.
Configure the dev profile for the isolated acceptance database using
runtime-injected credentials. Do not print credentials.

Execute the following sequence inside the isolated runtime:

    dbt parse --target dev
    dbt seed --target dev
    dbt run --target dev
    dbt test --target dev
    dbt test --target dev --select assert_generic_application_portal assert_url_normalization

Use explicit project, profile, target and log paths as required by the
container layout. The actual acceptance harness used temporary writable
paths, two threads, disabled PostgreSQL JIT and a statement timeout.

## Actual acceptance evidence

- Parse: 44 models, 6 seeds, 506 tests discovered.
- Migration registry: 001-010.
- Seeds: 6/6 successful.
- Models: 44/44 successful.
- dbt tests: 506/506 passed.
- Targeted fixture regression after security changes: 2/2 passed.
- Gold tables: 20.
- Silver tables including seeds: 23.
- Bronze content parity: all six tables passed.
- Bronze listings: 16.
- Collection runs: 23.
- Ingestion observations: 28.
- Listing history: 22.
- Invalid records: 0.
- Checkpoints: 0.
- Staging listings: 16.
- Silver listings: 16.
- Canonical opportunities: 16.
- Opportunity source mappings: 16.
- Gold opportunities: 16.
- Unmapped listings: 0.
- Duplicate mappings: 0.
- Orphan mappings: 0.
- Unmapped opportunities: 0.
- Missing Gold opportunities: 0.
- Unexpected Gold opportunities: 0.

## Security and data integrity

The acceptance runtime was isolated. Credentials were injected without
displaying values. Source code was mounted read-only during dbt execution.
Bronze row counts and content fingerprints were preserved.
The two userinfo fixtures contain explicitly synthetic test values.

## Limitations and downstream handoff

Acceptance used a bounded historical snapshot containing 14 real
listings and two synthetic records. No fresh scraping was performed.

The actual snapshot produced zero match pairs. Positive and negative
deduplication behavior was validated through dbt test cases, not through
a real-data cross-source merge in this snapshot.

Full-volume performance, production role deployment, release publication
and repeat-run idempotency are not certified by this phase.

Before publication, verify derived-key compatibility, canonical ID
continuity, saved-opportunity references, ClickHouse release parity,
backend contracts and Power BI relationships.

Do not mix old and new analytical key versions within one release.
Gold temporal semantics and analytical modeling remain in WS02-P02.
Final warehouse acceptance remains in WS02-P03.

## Section 21 acceptance

| Status | Result |
| --- | --- |
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_DBT_SQL_CASES |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED |
| RUNTIME_VALIDATION_STATUS | PASSED |
| LIVE_EXECUTION_STATUS | PASSED_HISTORICAL_REAL_DATA_REPLAY |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | PENDING |

Live execution refers to actual PostgreSQL/dbt transformation of the
bounded historical snapshot. External collection and ClickHouse
publication are outside this phase's scope.

Git delivery remains pending until commit, push, PR merge and
post-merge verification are completed.
