# WS01 - EgyIncs HTTP Partial Collection Recovery

## Objective

Preserve accepted collection results when a later listing request
or company enrichment request raises HTTPError.

## Initial state and provenance

- Base commit: faca2167e83be324012da727a1006a986151ae99.
- Branch: fix/egyincs-http-partial-recovery.
- Historical runtime: 92ee0f3.
- Two failed operational jobs runs recorded HTTPError.
- Existing company access denial handling was retained.

## Root cause and limitations

An unhandled HTTPError could escape the endpoint collection loop,
preventing accumulated accepted opportunities from reaching Bronze.

The precise upstream HTTP response and failing endpoint for the
historical operational failures remain unconfirmed.

## Implementation

- Preserve accepted opportunities after a subsequent HTTPError.
- Propagate source_error through endpoint and aggregate stop reasons.
- Retain failed behavior when no opportunities have been accepted.
- Prevent incomplete incremental coverage from advancing checkpoints.
- Preserve existing rejection, identity and persistence contracts.

## Validation evidence

- Existing collector tests: 38 passed.
- New HTTP recovery regression tests: 14 passed.
- Operational CLI and checkpoint regression tests: 94 passed.
- Total local tests: 146 passed.
- Static syntax and diff validation passed.

## Isolated PostgreSQL acceptance

Ten repository migrations were applied.

Full strategy validation:
- Partial and completed recovery runs persisted.
- Four listings and four history rows verified.

Incremental strategy validation:
- Initial checkpoint creation passed.
- Partial persistence passed.
- Existing checkpoint remained unchanged.
- Failed-run checkpoint protection passed.
- Successful recovery advanced the checkpoint.
- Partial and failed run history remained preserved.
- Eight unique listings, eight history rows and one checkpoint.

HTTP responses were simulated; PostgreSQL persistence was real.

## Security and data integrity

- Dedicated internal Docker network.
- No published database ports.
- Permanent databases and shared Airflow were not modified.
- No production checkpoints or historical records were modified.
- Scoped static security checks passed.
- No credential values were included in acceptance reports.

## Acceptance statuses

| Status | Result |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED |
| INTEGRATION_TEST_STATUS | PASSED_SCOPED |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED |
| LIVE_EXECUTION_STATUS | PENDING |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING |

## Remaining work

Deploy only through the coordinated Airflow delivery workflow.
Validate actual source connectivity and operational collection.
Verify partial persistence and checkpoint protection after deployment.
Complete Git delivery and post-merge verification.

## Multi-endpoint recovery follow-up

The original recovery implementation was integrated into main
through commit c4aa87f.

A subsequent review identified an additional failure path:
an HTTPError before accepting records from the second endpoint
could discard accepted results from the preceding endpoint.

The follow-up implementation preserves previously accepted
opportunities, records source_error for the failing endpoint,
and retains failed behavior when no opportunities were accepted.

Validation:
- Two additional multi-endpoint regression tests passed.
- All 54 focused EgyIncs tests passed in 0.93 seconds.
- Earlier 94 CLI and checkpoint tests remain applicable to
  the unchanged single-endpoint contracts.
- Previous isolated PostgreSQL acceptance remains valid
  for its original full and incremental single-endpoint scope.
- Multi-endpoint PostgreSQL acceptance is not independently certified.
- Live execution and operational acceptance remain pending.
