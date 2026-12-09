# Airflow Protected Executor Recovery

## Scope

Restore the missing protected warehouse executor, package it
in the Airflow runtime, correct downstream environment propagation,
and provide repeatable PostgreSQL runtime role provisioning.

## Provenance and root causes

- Baseline: main at 6e60905.
- Protected executor recovered from historical commit 3d9e35f.
- Historical tests recovered and adapted to the current cursor API.
- The downstream executor referenced a missing Python module.
- Docker packaging excluded the required executor.
- The dbt child environment omitted MATCHPOINT_ENVIRONMENT.
- Dedicated runtime logins required database-specific role activation.

## Implementation

- Restore dbt/run_protected.py.
- Include the executor in the Docker build context.
- Preserve advisory lock ownership across downstream stages.
- Propagate the normalized environment to the dbt child process.
- Add database/downstream_runtime_roles.sql.
- Preserve existing fail-closed security checks.

## Provisioning procedure

Requires PostgreSQL 16 and a warehouse administrator.

1. Verify the intended database and cluster identity.
2. Apply warehouse migrations and warehouse_privileges.sql.
3. Provision dedicated runtime logins through secure administration.
4. Execute downstream_runtime_roles.sql in the intended database
   using psql with ON_ERROR_STOP enabled.
5. Reconnect runtime sessions and verify their effective identities.

Credentials must be managed separately and never committed.

## Verified acceptance evidence

- 136 distinct guarded unit and regression tests passed.
- Two historical PostgreSQL integration tests passed.
- PostgreSQL migrations and empty Bronze verification passed.
- Advisory lock exclusion and release passed.
- Downstream regression: 81 passed, including the new
  environment propagation test. This includes repeated coverage.
- Transformation and loader effective identities passed.
- Loader security gate passed against 20 synthetic Gold tables.
- Unauthorized write privileges were rejected.
- Provisioning execution and repeated execution passed.
- Unsafe role membership was rejected.
- Both security gates passed after provisioning.

## Rejected approaches

- Restoring obsolete concurrency implementation.
- Activating SET ROLE only inside the security audit connection.
- Treating contaminated packaged-runtime fixtures as product defects.

## Security and data integrity

All database acceptance writes were confined to the isolated
PostgreSQL test cluster. No permanent warehouse writes occurred.
No credentials were printed. Existing historical data, checkpoints,
source contracts and analytical releases were preserved.

## Limitations

Synthetic Gold relations do not establish dbt model correctness.
Actual dbt and loader runtime sessions remain to be validated.
The recovered executor has not yet been rebuilt into a candidate image.
Full upstream-to-downstream operational acceptance remains pending.

## Section 21 status

IMPLEMENTATION_STATUS=COMPLETE_SCOPED
STATIC_VALIDATION_STATUS=PASSED_SCOPED
UNIT_TEST_STATUS=PASSED
INTEGRATION_TEST_STATUS=PASSED_SCOPED
RUNTIME_VALIDATION_STATUS=PASSED_SCOPED
LIVE_EXECUTION_STATUS=PENDING
OPERATIONAL_ACCEPTANCE_STATUS=NOT_ACCEPTED
GIT_DELIVERY_STATUS=PENDING
