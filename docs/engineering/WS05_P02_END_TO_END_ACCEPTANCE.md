# WS05-P02: Full End-to-End Pipeline Acceptance

## Final isolated acceptance • December 11, 2026

The existing downstream run ended success with four successful tasks. After the source-pulse SQL correction, genuine backend verification confirmed all eleven analytical routes against the accepted release. The completion XCom reported completed. This is isolated operational acceptance. Browser flows, Power BI refresh and production rollout remain outside the verified boundary.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

The local execution script passed four mocked orchestration scenarios (new, resumed, failed and uncertain run state), including deterministic identity, no duplicate triggers and 6 x 8 status coverage. The actual metadata monitoring path was exercised read-only and returned `not_found` for the new deterministic run, six retained Bronze runs and zero active Bronze runs. No live collection was triggered. Serving helper unit validation covered four release/type cases; actual serving validation waits for publication.

The complete user-run script monitors upstream, the gate-linked downstream run, protected dbt/publication task and backend consumption task. Power BI serving checks follow downstream success. Backend KPI parity review, recovery scenarios, final compatibility review and PR delivery remain open.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



### Objective and data flow

Collectors -> PostgreSQL Bronze -> dbt Silver and Gold ->
protected ClickHouse publication -> active analytical release ->
backend and Power BI consumption.

### Verified component evidence

- Candidate Airflow runtime provenance and DAG imports passed.
- Actual isolated dbt: 6 seeds, 44 models, 508 tests passed.
- Actual isolated ClickHouse load: 20 Gold artifacts validated.
- Atomic publication and rollback passed.
- Isolated backend built from the accepted main baseline.
- Backend health returned HTTP 200.
- Eleven analytical endpoints returned HTTP 200.
- Response contracts and intended release evidence passed.
- Active release remained unchanged during backend verification.

These component results are not a substitute for one complete
live pipeline execution.

### Mandatory remaining acceptance sequence

1. Use existing valid persisted collection evidence; no Airflow-triggered
   collection is authorized in this acceptance session.
2. Validate the exact persisted six-unit operational handoff.
3. Execute the downstream DAG through the actual Airflow Scheduler.
4. Verify protected transformation and ClickHouse publication.
5. Verify active-release evidence, rollback and analytical serving readiness.
6. Verify backend and Power BI consumption of a consistent release.
7. Verify recovery, security, data integrity and scoped Git delivery.

Do not reuse historical or partial runs as fresh operational
evidence. Do not publish incomplete coverage as successful
operational acceptance.

Actual scheduler execution remains blocked because the existing Airflow
acceptance scheduler has no configured downstream database or backend target
variables. Docker access is available, but scoped credentials were not
provisioned into the scheduler. No credentials were extracted or guessed.
Serving acceptance also remains blocked: independent Power BI queries do not
pin a release across publication or rollback, and multi-view atomic cutover
has not been established. These blockers do not certify the end-to-end DAG.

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
| IMPLEMENTATION_STATUS | IN_PROGRESS |
| STATIC_VALIDATION_STATUS | PASSED_SCOPED |
| UNIT_TEST_STATUS | PASSED (212 focused combined tests) |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PASSED_EXISTING_STARTUP_ONLY |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |


## December 9, 2026 - Forasna retirement and isolated acceptance

### Source policy

- Active collection: five sources and six collection units.
- Forasna: permanently disabled for collection and current opportunity
  eligibility; retained for historical analytics.
- Bayt and UN Volunteers: retained in storage but excluded from current
  collection, opportunity eligibility and serving analytics.
- Operational evidence contract: version 3.
- Historical recovery contracts remain unchanged.

### Verified acceptance evidence

- 324 cumulative focused unit and regression test successes.
- Actual dbt execution: 6 seeds, 44 models, 511 passing tests.
- Total cumulative successful test results: 835.
- Isolated PostgreSQL migrations through version 013.
- Bronze records preserved: 24,241.
- Gold canonical opportunities: 24,192.
- Analytics-eligible opportunities: 19,002.
- Analytics-eligible source listings: 19,051.
- Operationally eligible opportunities: 15,295.
- Forasna historical listings: 3,713.
- ClickHouse isolated load: 20 release tables; fact parity passed.
- Serving acceptance: 14 release-pinned views; KPI parity passed.
- Database privilege provisioning and data integrity checks passed.
- Changed-file secret pattern scan: zero findings.
- Full specialized secret scanner unavailable.
- Final focused source-mounted Docker regression: 212 Airflow, provenance
  fixture, security, operational-contract, and ClickHouse loader tests passed.
- Existing packaged image runtime manifest verified successfully with the
  packaged verifier. The image predates this local candidate and does not
  constitute candidate image provenance acceptance.
- Changed-file secret pattern scan: zero findings; `git diff --check` and
  Python compilation passed.
- Airflow runtime: zero DAG import errors; both DAGs remained paused; no DAG
  runs were initiated. Scheduler was temporarily connected only to the
  isolated downstream-acceptance network; the DAG processor was not attached.

### PR #45 final runtime attempt

The documented private Scheduler environment file was not present. The
running Scheduler has no downstream database or backend targets; no
credentials were provisioned, no DAG run ID exists, and no dbt, ClickHouse,
or Backend execution occurred in this continuation. The prior 212 passing
tests were reused. Operational acceptance remains **NOT_ACCEPTED**.

PR #45 is open at the pushed integration head. The GitHub integration rejected
the requested PR metadata update with HTTP 403, so its body/state could not be
updated. Do not merge until runtime and Power BI consistency gates pass.

### Remaining acceptance gates

- Provision the approved isolated Airflow runtime configuration so the
  Scheduler can authenticate as the authorized dedicated transformation and
  loader identities and reach only the isolated acceptance databases and
  backend.
- Validate those effective identities and inspect existing persisted
  six-unit evidence read-only. If evidence is incomplete or stale, retain the
  existing operational gate; do not collect from Airflow or weaken it.
- Implement an explicitly supported consumer release pin for Power BI, then
  run concurrent-read, publication, rollback, and failed-cutover acceptance.
- Validate packaged provenance tests against the final candidate image.
- Complete protected PR delivery and post-merge verification.

No permanent warehouse writes, Forasna collection, or operational
publication were performed during this acceptance checkpoint.

### Section 21 checkpoint

| Criterion | Status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED_SCOPED |
| UNIT_TEST_STATUS | PASSED |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED |
| RUNTIME_VALIDATION_STATUS | PASSED_COMPONENTS |
| LIVE_EXECUTION_STATUS | PARTIAL_COMPONENT_EXECUTION |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

## December 9, 2026 - candidate runtime continuation

- Recovered history contains only an older acceptance Compose wrapper; it
  requires a preexisting private environment file and targets a different
  environment. The new acceptance-only provisioner is
  `tools/acceptance/New-AirflowAcceptanceRuntime.ps1`.
- The helper's read-only check passed for the uniquely identified isolated
  PostgreSQL, ClickHouse, Backend, and internal network targets. It confirmed
  the candidate image revision without reading credentials or changing
  services or databases.
- Compose validation passed using isolated placeholders; no services started.
- Focused source-mounted regression: 88 passed, 2 packaged-provenance tests
  excluded for the image run. The candidate overlay reused
  `matchpoint-airflow:final-test-v3` virtual environments and added the
  committed runtime sources and manifest without installing dependencies.
- Both packaged-provenance tests passed against
  `matchpoint-airflow:acceptance-7d377bd5a73c` (2 passed).
- No Scheduler stack was started and no DAG was triggered. The helper still
  requires the four existing scoped passwords (ingestion, dbt, loader, and
  ClickHouse publisher) through secure prompts, plus the two acceptance
  database names. Actual DAG, dbt, publication, Backend and Power BI runtime
  acceptance therefore remain pending.
- Local commits: `385ca57` and `7d377bd`. No push or PR #45 update was made;
  the PR remains unmerged.

Section 21 status: `IMPLEMENTATION_STATUS=COMPLETE_SCOPED`,
`STATIC_VALIDATION_STATUS=PASSED_SCOPED`,
`UNIT_TEST_STATUS=PASSED_FOCUSED (88 + 2 packaged provenance)`,
`INTEGRATION_TEST_STATUS=PASSED_COMPONENTS`,
`RUNTIME_VALIDATION_STATUS=PASSED_ISOLATED_TARGET_PREFLIGHT`,
`LIVE_EXECUTION_STATUS=NOT_EXECUTED`,
`OPERATIONAL_ACCEPTANCE_STATUS=NOT_ACCEPTED`,
`GIT_DELIVERY_STATUS=LOCAL_COMMITS_ONLY`.

### Disposable runtime checkpoint, 2026-12-10

Backend exit 139 traced to a cached image using Npgsql for the application database. The compatible cached SQL Server image reached healthy status on both database checks with the scoped application account. The Scheduler registered the downstream DAG. A legitimate run is blocked by zero Bronze runs and zero listings in the disposable warehouse, with no authorized fresh export available. No DAG run ID, task statuses, or release ID exist for this attempt.

### Historical Bronze transfer assessment

The earlier 24,241-listing verification establishes historical data integrity and dbt execution for that snapshot. It does not establish six eligible runs within the current 72-hour window. The read-only dbt adapter query passed from the disposable Scheduler. This check did not materialize models.

Use the [read-only source audit](../../tools/acceptance/audit_historical_bronze.sql) through an authorized source identity before export. It reports per-unit counts for compatible historical and fresh runs without printing UUIDs. A fresh full handoff needs one completed full run for each unit. A fresh recurring handoff needs one completed incremental run for each EgyIncs scope and one completed full run for each other unit.

The current Docker metadata did not establish an eligible historical source with the exact catalog and exclusive volume. No source database session or export was attempted. The freshness and completeness of its current run rows remain unverified. The next prerequisite is an authorized source operator who can run the audit or provide an approved snapshot with its original handoff.

An authorized PostgreSQL operator can take a consistent snapshot of the Bronze tables, including collection runs, listings, history, ingestion observations, invalid records and checkpoints, and provide the corresponding original handoff evidence over an approved private channel. Retain UUIDs, timestamps, statuses, contract versions, and original metadata. Verify the archive and schema migrations, then restore the data into the empty disposable warehouse in a single transaction with foreign key checks enabled. Compare source and destination counts and integrity checks, reconcile identity sequences after restore, and submit only a handoff that passes the existing gate. Source settings and credentials are not part of the export.

### Scheduler rejection test

The real Scheduler ran `manual__disposable_missing_bronze_20261210` on `matchpoint_downstream` without collection evidence. The DAG ended `failed`. Task `validate_environment_and_run_identity` failed. Tasks `protected_transform_to_publication`, `verify_backend_analytical_consumption`, and `pipeline_completion` each ended `upstream_failed`. The Scheduler recorded task startup DNS errors, so this run does not establish that the validation callable ran. The database gate independently rejected empty input. A subsequent check confirmed that the Scheduler could resolve and reach the Airflow API over the private network.

The Scheduler recheck `manual__disposable_missing_bronze_recheck_20261210` reproduced the same task states. This time the task log confirmed a `ConfigurationError` for missing Bronze input. The run validated rejection at the actual Scheduler task boundary. No transformation, publication, release consumption, or collection ran.
