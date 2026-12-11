# WS05-P00 Downstream Integration

## Final isolated acceptance • December 11, 2026

The original dbt execution ran 37 table models and passed 512 tests. The operator accepted the current 20-table Gold snapshot as a new publication baseline. Its SHA-256 was verified again under the warehouse lock alongside the five Bronze identities and the prior validation XCom. No saved post-dbt content digest proves historical continuity.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

The downstream DAG is available and unpaused. Current isolated dbt execution remains pending; historical discovery and test counts are not current execution evidence.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



## Downstream Warehouse Security Gate

## December 9 integration checkpoint

### PR #45 runtime continuation

The current Scheduler still lacks its approved isolated downstream
configuration; the documented ignored environment file is absent. No
effective runtime identities, targets, or downstream task execution could be
validated. Reused prior 212-test evidence. Operational acceptance remains
pending; no credentials were read from Docker metadata.

Source-mounted Docker regression passed 212 Airflow orchestration,
downstream-security, operational-contract, provenance-fixture, and loader tests. Provenance tests passed, and the
existing packaged image manifest verified. The existing scheduler
has no approved isolated downstream targets configured, so dedicated identity
authentication, dbt execution, publication, and backend acceptance were not
run. Runtime acceptance remains pending; security gates remain enabled.

### Implementation
- Added fail-closed PostgreSQL privilege validation.
- Integrated production checks before dbt stages and loader execution.
- Validated database identity, effective roles, login separation,
  role attributes, relation ownership and schema privileges.
- Checked table-level and column-level access restrictions.
- Preserved existing publication locks and release reconciliation.
- No warehouse grants or production data were modified.

### Validation Evidence
- Existing orchestration regression: 46 passed.
- Security unit tests: 18 passed.
- Protected execution gate tests: 3 passed.
- Runtime security checks: 6/6 passed.
- Actual warehouse relations: Bronze 6, Silver 30, Gold 20.
- Incorrect database and swapped runtime identities rejected.
- Syntax and staged diff validation passed.
- Targeted secret-pattern scan: zero matches.

### Acceptance Status
- IMPLEMENTATION_STATUS: COMPLETE_SCOPED_SECURITY_GATE
- STATIC_VALIDATION_STATUS: PASSED
- UNIT_TEST_STATUS: PASSED
- INTEGRATION_TEST_STATUS: PASSED_SCOPED
- RUNTIME_VALIDATION_STATUS: PASSED_READ_ONLY
- LIVE_EXECUTION_STATUS: PENDING_FULL_PIPELINE
- OPERATIONAL_ACCEPTANCE_STATUS: NOT_ACCEPTED
- GIT_DELIVERY_STATUS: PENDING_PR_VERIFICATION

### Remaining Work
- Validate privileges after an actual dbt rebuild.
- Verify exact production model and connection target contracts.
- Review inherited role memberships and additional privilege paths.
- Complete protected publication and downstream operational acceptance.
- Verify scheduled upstream-to-downstream execution.

## Security Gate Hardening - Follow-up

### Scope
- Removed environment-conditional bypass around transformation and loader security checks.
- Enforced production environment validation inside the runtime identity verifier.
- Production runtime secret validation cannot be disabled through configuration.
- Preserved dedicated transformation and loader identities.
- Preserved recursive role-membership and unsafe privilege checks.
- Preserved exact 20-model Gold contract validation.
- Bootstrap remains restricted to transformation execution.

### Test Isolation
- Isolated the runtime security verifier in orchestration regression tests.
- Kept security unit tests independent and active.
- Added non-production environment rejection coverage.
- Added production gate integration coverage.
- Test-only credentials were used only in isolated test configuration.

### Actual Validation Results
- Orchestration and security regression: 80 passed.
- Runtime hardening checks: 5/5 passed.
- Previous runtime security checks: 6/6 passed.
- Gold contract: 20 models verified.
- Diff check: passed.
- Secret pattern scan: zero matches.
- Production database writes: none.
- dbt execution: not performed.
- ClickHouse publication: not performed.
- Airflow restart or interruption: none.

### Section 21 Acceptance Status
- IMPLEMENTATION_STATUS: COMPLETE_SCOPED
- STATIC_VALIDATION_STATUS: PASSED
- UNIT_TEST_STATUS: PASSED
- INTEGRATION_TEST_STATUS: PASSED_SCOPED
- RUNTIME_VALIDATION_STATUS: PASSED_READ_ONLY
- LIVE_EXECUTION_STATUS: PENDING
- OPERATIONAL_ACCEPTANCE_STATUS: NOT_ACCEPTED
- GIT_DELIVERY_STATUS: PENDING_PR

### Remaining Work
- Validate default privileges after actual dbt model creation and replacement.
- Execute isolated dbt bootstrap and full transformation lifecycle.
- Validate ClickHouse publication and release reconciliation.
- Complete live downstream operational acceptance.

## Integrated Acceptance Update - 2026-12-09

### Actual isolated warehouse transformation

The permanent warehouse was backed up and restored into
a dedicated isolated PostgreSQL environment.

Restored Bronze listing count: 24126.
Count parity passed; full historical content fingerprint
parity was not established by this restore check.

Actual restricted transformation and loader identities
were provisioned and verified.

Actual dbt execution:
- Seeds: 6/6, approximately 11 seconds.
- Models: 44/44, approximately 50.5 seconds.
- Tests: 508/508, approximately 32.2 seconds.
- Errors, failures, warnings and skipped tests: zero.
- Silver relations: 30.
- Gold relations: 20.
- Bronze listing count unchanged.

Migration registry verification now requires 001 through 011.
The transformation identity has restricted version-column access.
Packaged bootstrap verification passed without administrative writes.

The standalone dbt image was not independently accepted.

### Protected execution

The recovered executor retains one warehouse advisory lock
across transformation and publication.

Operational evidence is checked before transformation and
again before loader execution.

Two focused sequencing regression cases passed, including
second-gate rejection, loader exclusion and lock release.
These regression cases use simulated lock management.

Actual full protected execution with fresh collection evidence
remains pending. The successful dbt component execution
did not itself establish protected DAG execution.

### Shared provenance and governance

- Integrated main baseline: 33080fcc83391405c57ba3c64b92bda011f0aaf2.
- Candidate implementation: 8e55a3502acc48dd2de2ffdd81b2a500173d911e.
- Candidate branch: fix/airflow-operational-handoff.
- Historical protected executor: ef6a66b, recovered from 3d9e35f.
- Security foundations: 6d1e73c and 20c6446.
- Active scope: six sources, seven collection units.
- Data contract: 3.0.0; content hash version: 1.
- Historical nine-unit recovery contract remains preserved.
- Permanent data, historical checkpoints and releases were not
  modified during the current isolated acceptance operation.
- Credentials and private configuration must never be documented.
- Final security review, delivery and post-merge verification remain pending.

### Current Section 21 status

| Criterion | Status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_SCOPED (212 combined focused tests) |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PENDING_ISOLATED_AUTHENTICATION |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

### Disposable runtime checkpoint, 2026-12-10

The isolated Scheduler verified packaged provenance and authenticated as the restricted warehouse and ClickHouse runtime identities. Backend returned HTTP 200 on `/health` with healthy SQL Server and PostgreSQL checks. The runtime gate rejected empty evidence, so no downstream transformations or release consumption were demonstrated.
