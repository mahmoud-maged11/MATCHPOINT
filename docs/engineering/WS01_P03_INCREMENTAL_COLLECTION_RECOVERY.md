# WS01-P03 - Essential Incremental Collection and Recovery

## 1. Objective and scope

Deliver essential incremental collection for EgyIncs jobs and courses,
transactional checkpoint advancement, concurrency protection and basic recovery.

The reduced Live Beta roadmap contains 65 phases across ten workstreams.
WS01 contains five phases, P00 through P04.

Advanced recovery, historical backfills, encrypted snapshots and unsupported
incremental sources are excluded from this phase.

## 2. Implementation provenance

Branch: feature/ws01-p03-incremental-recovery
Base commit: f7047c11dc8b8e6b8e214a249d7baf61e6ce159e

Existing accepted P00-P02 contracts and historical implementation were reused.
Historical recovery reference: delivery/phase2.
No wholesale historical branch merge was performed.

## 3. Implementation and architecture

CLI -> CheckpointIntent -> IncrementalWindow -> EgyIncs API ->
coverage validation -> Bronze transaction -> checkpoint CAS.

- Independent jobs and lp_course checkpoints.
- Explicit bootstrap required when no checkpoint exists.
- Five-minute overlap and two-minute safety lag.
- UTC watermark normalization.
- Authoritative collection run IDs.
- Registered checkpoint intent binding.
- Conditional checkpoint advancement and transaction rollback.
- Incomplete and failed runs cannot advance checkpoints.
- Basic recovery starts a new run from the unchanged checkpoint.
- Compatible persistence and advisory-lock protections retained.

## 4. Problems and solutions

The CLI initially lacked integration with existing checkpoint persistence.
The incremental intent and collection window were connected to the CLI.

The first live execution failed before run registration.
Confirmed cause: missing dotenv and requests dependencies in the old
PostgreSQL acceptance image.

A dedicated P03 acceptance image was built using scraper requirements.
All required runtime imports passed.

The initial successful live window contained no modified records.
A bounded source probe found 16 jobs within 24 hours.
A separate acceptance database was used to validate actual persistence.

## 5. Runtime and tools

- Windows PowerShell 5.1.
- Docker isolated acceptance containers.
- PostgreSQL with eight SQL migrations applied.
- Python 3.12.10 host test environment.
- python-dotenv 1.2.4.
- requests 2.34.2.
- psycopg2-binary 2.9.11.
- pytest.
- Dedicated internal database network and collector egress network.
- No published PostgreSQL ports.

Production migration registry execution was not independently repeated.

## 6. Validation evidence

### Unit and regression tests

Final regression acceptance:
- Collector tests: 808 passed in 4.64 seconds.
- Airflow and ClickHouse Loader: 176 passed and 11 subtests passed.
- Combined total: 984 passed and 11 subtests passed.
- No failed tests.
- Six new test files and 48 new test functions.
- No baseline test files removed.
- Previous bootstrap guard replaced by incremental bootstrap coverage.
External network and database connections blocked.
Exit code: 0.

Command: pytest tests -q --tb=no --show-capture=no -p no:cacheprovider

### PostgreSQL integration

Actual isolated PostgreSQL validation passed:

- Initial checkpoint creation and subsequent advancement.
- Stale checkpoint rejection.
- Transaction rollback for run and checkpoint state.
- Partial-run checkpoint protection.
- Endpoint isolation.
- Two concurrent finalizations: one winner and one rejection.
- Failed-run finalization.
- Failed-run checkpoint protection.
- Recovery using a new run ID.
- Successful recovery checkpoint advancement.
- Preservation of failed-run history.

The concurrency test used empty opportunity batches.
Listing-level rollback is not independently certified by that test.

### Live incremental execution

Actual CLI execution completed twice for each EgyIncs endpoint.
All four runs exited successfully and advanced their own checkpoints.
Endpoint isolation passed in all four runs.

Initial window results: zero listings and zero invalid records.

The bounded source probe returned:
- Jobs, six hours: 0.
- Jobs, 24 hours: 16.
- Courses, six and 24 hours: 0.

A separate 24-hour jobs acceptance run returned:

- Source listings: 16.
- Source listing history: 16.
- Ingestion observations: 16.
- Invalid records: 0.
- Checkpoints: 1.
- Run status: completed.
- CLI exit: 0.
- Checkpoint advancement: passed.

Reproduction command in the isolated configured collector runtime:

python -m scrapers.main --source egyincs --mode api --endpoint jobs --storage postgres --load-strategy incremental --max-jobs 100 --page-size 20 --max-pages 5

Use a unique authoritative run ID and an isolated recent fixture checkpoint.
Never use a production checkpoint for this acceptance procedure.

## 7. Scope cleanup

Eleven deferred or temporary files were moved outside the repository.
Their backups were preserved.

Unintegrated snapshot, coverage, result and retry components were excluded.
Temporary virtual environment excluded locally from Git.

No historical branches were deleted.

## 8. Security and data integrity

Static syntax validation passed for 16 candidate Python files.
Targeted credential-pattern scan returned zero candidates.
Git diff whitespace validation passed.

Diagnostics were sanitized.
No secret values were printed.
No accepted production databases or releases were modified.
No full historical bootstrap was executed.

The targeted pattern scan is not a comprehensive vulnerability assessment.

## 9. Limitations

- Initial checkpoints were synthetic acceptance fixtures.
- Historical source coverage is not certified.
- Nonempty live course persistence remains unverified because no recent
  modified courses were available.
- Advanced recovery and protected advisory-lock execution are not separately
  operationally certified.
- Production rejection fingerprint key provisioning remains outstanding.
- Regression scope difference reconciled by executing the remaining
  Airflow and ClickHouse Loader tests.
- Git delivery remains pending.

## 10. Acceptance statuses

| Status | Result |
| --- | --- |
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED |
| INTEGRATION_TEST_STATUS | PASSED_SCOPED |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED |
| LIVE_EXECUTION_STATUS | PASSED_BOUNDED |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED |
| GIT_DELIVERY_STATUS | MERGED_PR_18 |

## 11. Next handoff

WS01-P04: Data Integrity, Bronze Integration and Final Collector Acceptance.

Reuse compatible accepted evidence. Validate only remaining data integrity,
Bronze integration and downstream compatibility requirements.
Do not repeat expensive live collection without a justified need.

Delivery verified through PR18 on main commit b7beb31093bb10f99d6f378828ccae4058c85844.
