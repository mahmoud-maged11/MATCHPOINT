# WS01-P02 - Data Contracts and Validation

## 1. Objective and scope

Validate collector data contracts, authoritative run identity,
Bronze persistence, rejection evidence and collection counters
across the seven active collection units.

## 2. Implementation provenance

- Baseline main: cca6407ed7963e8220a13ed42a94a11df0b38fe6.
- Working branch: feature/ws01-p02-data-contracts-validation.
- Rejection policy and its tests recovered from delivery/phase2.
- Existing psycopg2 Bronze adapter retained and extended.
- P00 PostgreSQL acceptance harness adapted for P02.
- P01 bounded live collection factories reused.
- No wholesale legacy branch merge.

## 3. Problems and solutions

- Collector-generated run IDs could differ from orchestration IDs.
  Added authoritative UUID propagation.
- Invalid records were not persisted by the Bronze adapter.
  Integrated sanitized rejection persistence within the transaction.
- Collection counters did not distinguish persisted outcomes.
  Added database-derived inserted, updated, unchanged and invalid counts.
- Duplicate rejection evidence could inflate rejection counts.
  Added deterministic rejection hashing and conflict protection.
- Blank source identities could reach database persistence.
  Added explicit identity validation.
- Existing run metadata did not enforce load strategy compatibility.
  Added strategy validation.
- Persistent Egyincs endpoint validation occurred after collection.
  Moved validation before collector initialization.
- Raw exception messages could expose sensitive information.
  Restricted collector failure diagnostics to exception categories.

## 4. Architecture and compatibility

Collector -> Opportunity validation -> Bronze transaction.

Rejected records -> RejectionPolicy -> sanitized evidence ->
bronze.invalid_records.

Existing contract version 3.0.0 and hash version 1 retained.
Canonical identity and history architecture preserved.
No new database migration introduced by P02.

Existing empty-array storage behavior retained pending downstream
Silver and Gold compatibility review.

## 5. Runtime and tools

- Windows PowerShell 5.1.
- Existing P01 Python virtual environment reused.
- pytest for regression and contract tests.
- Docker and isolated PostgreSQL acceptance environment.
- Existing warehouse migration runner.
- psycopg2 Bronze persistence adapter.

Exact dependency versions were not independently captured in this
checkpoint.

## 6. Validation evidence

### Unit and regression tests

- Initial focused tests: 90 passed.
- Full suite: 705 passed, 33 setup errors.
- All 33 errors concerned retired Bayt and UN Volunteers configuration.
- Active regression suite: 627 passed.
- Configuration-focused tests: 55 passed.
- Final focused guard tests: 59 passed, exit 0.

Historical source tests retained. Retired sources were not reactivated.

### PostgreSQL integration

Command:

    powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File tools/ws01p02_pg_acceptance.ps1

Result: 16 scenarios passed, exit 0.

Covered:
- Isolation guard and eight migrations.
- Authoritative UUID and initial persistence.
- Content version progression.
- Finalized run replay rejection.
- History and observation integrity.
- Persisted run identity.
- Airflow gate compatibility.
- Invalid handoff rejection.
- Transaction rollback.
- Rejection persistence and counters.
- Rejection deduplication.
- Rejection classification and sanitization.

### Bounded live validation

Command:

    python -m tools.ws01_p02_live

Targeted retry:

    python -m tools.ws01_p02_live nti_training

All seven active units passed across the two executions:
Wuzzuf, Forasna, Egyincs Jobs, Egyincs Courses,
ITIDA, NTI and Devpost.

Total: 14 live records.
Missing required source identities: 0.
Contract violations: 0.
Authoritative run identity checks: passed.
Live database writes: none.

No naturally rejected records occurred in these bounded live samples.
Rejection persistence was verified using synthetic PostgreSQL fixtures.

## 7. Issues encountered

- PowerShell native argument quoting broke Docker template parsing.
  Escaped template quotation marks for PowerShell 5.1.
  Isolation validation subsequently passed.
- NTI returned ConnectTimeout on the first bounded execution.
  Targeted retry succeeded without code changes.
  Exact underlying network cause remains unconfirmed.
- Historical retired-source tests lack active source configuration.
  Active regression executed separately without reactivating sources.

## 8. Security

- Ten implementation and test files scanned.
- Zero candidates from the scoped secret-pattern scan.
- Python syntax validation passed.
- No secret values printed.
- Docker inspection restricted to allowlisted metadata.
- Rejection fingerprints use a secret key.
- Actual fingerprint key must not be committed.
- Missing or undersized key rejects invalid-record persistence
  before database connection.

Production key provisioning remains required.
The current implementation does not enforce key availability
before every collection begins.

The pattern scan is not a comprehensive security audit.

## 9. Limitations and outstanding acceptance

- Live source validation was bounded, not full collection.
- Live records were not persisted in the isolated database.
- PostgreSQL acceptance used controlled fixtures.
- Final configuration changes received focused regression testing.
- Stable REJECTION_FINGERPRINT_KEY provisioning must be integrated
  into Airflow and Azure runtime configuration.
- Downstream null versus empty-array semantics remain unchanged.
- Full collection and live Bronze handoff remain subject to P05.
- Final operational acceptance and Git delivery remain pending.

## 10. Acceptance statuses

| Status | Result |
| --- | --- |
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_ACTIVE_SCOPE |
| INTEGRATION_TEST_STATUS | PASSED_FIXTURE |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED |
| LIVE_EXECUTION_STATUS | PASSED_BOUNDED |
| OPERATIONAL_ACCEPTANCE_STATUS | FINAL_REVIEW_PENDING |
| GIT_DELIVERY_STATUS | NOT_STARTED |

## 11. Next handoff

WS01-P03: Incremental Collection and Recovery.

Preserve the accepted Bronze contract, authoritative run IDs,
rejection evidence and transactional integrity.

Do not claim incremental recovery support from P02 evidence.


## 12. Final regression after lifecycle and test isolation

Post-implementation verification on 2026-12-07:

- Bayt and UN Volunteers historical unit tests: 111 passed.
- Full regression: 919 passed, 11 subtests passed, zero skipped.
- Source governance, CLI lifecycle and rejection policy: 79 passed.
- Lifecycle focused regression: 60 passed.
- Git diff whitespace validation: passed.
- Retired-source tests use test-only configuration mocks.
  Neither source was re-enabled in production.
- Lifecycle changes register runs before collection and
  finalize registered collector failures as failed runs.

Final operational acceptance remains subject to PR review,
branch protection, compatibility checks and required approvals.
