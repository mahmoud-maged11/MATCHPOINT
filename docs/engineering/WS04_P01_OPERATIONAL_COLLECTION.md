# WS04-P01: Operational Collection and Checkpoint Compatibility

## Final isolated acceptance • December 11, 2026

The strict v4 gate accepted five finalized Bronze units across four sources. Wuzzuf, Devpost and NTI retained their original successful evidence. EgyIncs Jobs reused its finalized Bronze UUID through validated task execution. Courses reached genuine source exhaustion and accepted 317 records. ITIDA historical analytics remain eligible. Forasna has zero coverage.

The [final delivery report](AIRFLOW_FINAL_DELIVERY.md) identifies the accepted runs, release, limitations and integration status. Earlier dated checkpoints below record the evidence available at the time.

## Current isolated acceptance checkpoint — 2026-12-10

All six previous collector tasks exited 1 with summaries and run identities. Bronze retained six failed runs with ConnectionError and zero source listings. Both help-environment comparisons passed. No new collection has run.

Confirmed blocker: the LocalExecutor scheduler had only two internal networks and no default route. Both networks remain internal; the scoped `tools/acceptance/airflow-collector-egress.override.yml` now provides a separate bridge attached only to the scheduler. No collector or image change was required. Protected services were not targeted for deployment. Network verification passed. Preflight found zero active DAG/Bronze runs, zero import errors, pool size two, manual-only scheduling and valid packaged provenance.

The working branch remains `integration/airflow-final-acceptance` at `ead1d5f`; fetched main is `0c793192`. PR #45 is open and unmerged. Existing local work is preserved. The diagnostic image is temporary and must not be merged into production. Current changes are uncommitted and end-to-end acceptance remains pending user execution.

Run locally with Windows PowerShell 5.1:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Zalot\Graduation-Project-Airflow-Final\tools\acceptance\Invoke-AirflowFullAcceptance.ps1"
```

The script changes only Airflow operational run state and, through the approved DAGs, isolated business data/publication. It also writes a persistent run checkpoint and sanitized summary under the existing private acceptance directory. It does not deploy containers, rebuild images, alter networks/volumes/ports, touch production databases, edit Power BI, or change Git. Restarting resumes monitoring the deterministic run; failures are never automatically retriggered. The six failed Bronze runs are retained. The output includes all eight Section 21 statuses for all six phases; operational acceptance stays pending evidence review, even after successful DAG execution. Return the consolidated JSON summary for the next acceptance decision.



Date: 2026-12-08

## 1. Objective
Implement bounded collection limits, pagination correctness and backward-compatible incremental checkpoints.

## 2. Provenance
Branch: feature/ws04-p01-operational-collection.
Baseline: bf8829baab3f4a0e25909e7bdc816a26741ff517.
WS04-P00 was merged through PR #28. The current integration candidate
supersedes the historical seven-unit source scope with five active sources
and six collection units (Wuzzuf, EgyIncs Jobs, EgyIncs Courses / lp_course,
ITIDA, NTI and Devpost). Forasna is disabled for collection; historical
records remain preserved for analytics.

## December 9 integration checkpoint

### PR #45 continuation

No collection task was run. Reused prior 212-test evidence. The documented
ignored Scheduler environment file is absent, preventing candidate runtime
configuration and Scheduler-driven validation of the existing persisted
handoff. Preserve the six-unit evidence gate; live and operational acceptance
remain unaccepted.

Candidate Airflow orchestration and handoff contract tests passed in the
existing test image (112 focused Airflow tests). No collection task ran. Both
existing DAGs were paused and imported without errors, but the running
Scheduler still uses the prior packaged image. Candidate Scheduler execution
and validation of existing persisted six-unit evidence remain pending
provisioned isolated runtime configuration. Do not report live or operational
acceptance from component tests.

## 3. Implementation
Created shared collection limit helpers.
Updated Devpost, EgyIncs, Forasna, ITIDA, NTI and Wuzzuf API.

## Authorized isolated EgyIncs Jobs rejection policy

For a full EgyIncs `jobs` run only, a single source record rejected solely
because its opportunity type is genuinely unclassifiable may coexist with a
completed run when the source is exhausted, all accepted records are persisted,
the rejected record is durably recorded in `bronze.invalid_records`, and every
source and Bronze counter reconciles. The rejection count is capped at one and
the rate at 0.1% of fetched source records; both limits apply. Bronze records
only the allowlisted reason code `opportunity_type`, the sanitized exception
classification, and the existing safe identity evidence. Raw payload and
exception text remain excluded.

This exception preserves valid source opportunities when one record lacks
classifiable source metadata. It does not invent a taxonomy value or treat
failed traversal as completion. Page/record caps, network failures, incomplete
traversal, deferred enrichment, unexpected errors, non-type validation failures,
counter mismatches, incomplete persistence, and any rejected incremental run
remain blocking. Incremental checkpoint advancement continues to require zero
rejections. The run stays `completed` only after the collector, transactional
Bronze writer, Airflow runner, durable evidence check, existing gate, and
`verify_operational_runs_v3` agree; the downstream handoff still contains all
six active collection units.

ITIDA now retains already completed in-memory program/event records when a
later traversal stage throws. Those records are transactionally persisted with
`source_error` and `partial` status; the original exception type and allowlisted
failure stage are logged without the raw message. The strict gate continues to
block that run and no downstream handoff is emitted.
Fixed pagination, exhaustion and source stop-reason handling.
Added legacy checkpoint normalization.

## 4. Checkpoint compatibility
Historical checkpoint format: timestamp.
Canonical format: modified_gmt.
Both formats are accepted strictly on reads.
New writes use modified_gmt.
Ambiguous keys, malformed timestamps, non-UTC values and invalid precision are rejected.
SQL CAS supports both formats.
Historical database checkpoint was not modified.

## 5. Historical evidence
Previous watermark: 2026-11-27T11:46:29Z.
Window upper bound: 2026-11-27T11:48:25Z.
Stored and finalized timestamps matched.
Accepted count: zero.
Expected total: zero.
Pages seen: one.
Expected pages: zero.
Historical checkpoint was inspected read-only.

## 6. Atomicity
Transaction and predecessor guards preserved.
Atomicity tests: 5/5 passed.
Persistent database CAS acceptance remains pending.

## 7. Regression
Focused checkpoint tests: 28 passed.
Collector regression: 265 passed.
Final combined regression: 270 passed.
Python compileall: passed.
Diff check: passed.
Security pattern findings: zero.

## 8. Security and integrity
No secrets printed.
No credentials changed.
No database writes.
No live collection.
No DAG triggers.
No historical checkpoint modification.

## 9. Section 21 status

| Criterion | Status |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_270_OF_270 |
| INTEGRATION_TEST_STATUS | PASSED_ISOLATED_FIXTURES |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | PENDING_COMMIT_PUSH_PR |

## 10. Remaining work
Persistent PostgreSQL CAS acceptance.
Packaged Airflow runtime validation.
Bounded live collection.
Checkpoint advancement and recovery validation.
PR delivery and post-merge verification.

## 11. Handoff
Continue with runtime compatibility, protected live collection and operational acceptance.
## Warehouse Lookup Runtime Correction

- Root cause: Airflow warehouse lookup and orphan handling require psycopg 3, which was missing from the collectors environment.
- Fix: pin psycopg[binary]==3.2.13, retain psycopg2==2.9.11, and enforce both imports during image construction.
- Regression: 8 tests passed.
- Image construction and pip dependency validation passed.
- Actual PostgreSQL lookup acceptance passed for run status, details, running runs and checkpoint existence.
- Existing bounded run: 6cb0b54c-ce13-4a6a-8f86-0daa55dcf1e6.
- Persisted result: partial; received 5, unchanged 5, all other counters zero.
- Historical checkpoint predecessor preserved.
- No additional collection, database writes or downstream publication.
- Validated image revision: 1fe7b1443c6946dc183db0eb0973e48fdb92db52.
- Production deployment and full operational acceptance remain pending.


### EgyIncs reliability diagnostics

- Baseline: main at 624f21e7421beec2e9be3be7af7b994990876a53.
- Authorized jobs bootstrap failed with HTTPError before Bronze persistence.
- Historical and current collectors produced identical bounded results:
  200 fetched, 197 accepted, 3 invalid, 10 pages.
- Historical Bronze audit identified 20 ValueError rejections.
- Confirmed defect: insufficient structured failure diagnostics.
- Added allowlisted HTTP status, operation, page and validation reason events.
- Preserved checkpoint, persistence and acceptance rules.
- Regression: 125 passed.
- Diagnostic allowlist and sanitization: 9 assertions passed.
- Simulated runner diagnostic pipeline: 9 assertions passed.
- No database writes or additional source requests during patch validation.
- HTTP failure root cause remains unconfirmed.
- Live operational acceptance and Git delivery remain pending.

## EgyIncs Resilience and Partial Persistence

### Root Cause and Implementation

- Company endpoint HTTP 401/403 responses previously aborted collection.
- Added a collection-scoped company access circuit breaker without bypassing access restrictions.
- Deferred records are excluded from persistence to protect historical organization values and content hashes.
- Deferred enrichment prevents completed collection status and checkpoint advancement.
- Added conservative title-based classification for selected ambiguous taxonomy combinations.
- Historical replay recovered 49 classifications with zero observed regressions; six cases remain unresolved.

### Validation Evidence

- Focused regression: 148 passed.
- Final regression: 195 passed across 12 test files.
- Diff validation passed; secret pattern hits: zero.
- Isolated PostgreSQL writer acceptance passed.
- Isolated run: 253677a2-614c-4634-9d8c-9be001b56963.
- Partial persistence inserted one synthetic record.
- Historical organization/content-hash fingerprint unchanged.
- Jobs checkpoint unchanged.
- PostgreSQL Gold privilege lifecycle: create, rebuild, read,
  write restriction and rollback checks passed.
- Production database unchanged.
- No external source requests during validation.

### Section 21 Acceptance

- IMPLEMENTATION_STATUS: COMPLETE
- STATIC_VALIDATION_STATUS: PASSED
- UNIT_TEST_STATUS: PASSED
- INTEGRATION_TEST_STATUS: PASSED_SCOPED
- RUNTIME_VALIDATION_STATUS: PASSED_ISOLATED
- LIVE_EXECUTION_STATUS: BLOCKED
- OPERATIONAL_ACCEPTANCE_STATUS: NOT_ACCEPTED
- GIT_DELIVERY_STATUS: PENDING_PR_MERGE

External source access remains unresolved. Synthetic persistence
validation does not establish live source coverage or production
runtime acceptance. No checkpoint advancement is authorized for
incomplete collection. Actual dbt privilege lifecycle validation
remains pending.

## Devpost Rejection Diagnostics

- Live collection received 90 records: 29 inserted, 21 updated,
  39 unchanged and one rejected.
- Bronze run: ab6de80a-7e7f-45db-a560-76e7f4fcc0aa.
- Collection remained partial.
- Existing rejection sanitization intentionally removed the original error.
- Added allowlisted Devpost rejection reasons without retaining raw errors.
- Unknown reasons remain unclassified.
- Updated the strict security payload contract.
- Initial regression: 143 passed, one contract assertion failed.
- Corrected security regression: 58 passed.
- No production writes or external requests during validation.
- Original rejection root cause remains unknown.
- Live diagnostic acceptance remains pending.

## Integrated Acceptance Update - 2026-12-09

### Live collection and Bronze handoff

Current collector fixes were reconciled against main.
No collector differences were found between the accepted
baseline and the candidate source inventory.

Relevant historical fixes include cae8dd7, 699bde3,
c4aa87f, e23e690, 75eb6a4, 2dfc5d9 and 2a3b005.

The isolated PostgreSQL environment uses a dedicated
ingestion login and restricted effective ingestion role.

Initial collection startup failed before Bronze registration.
Confirmed causes were missing mandatory collector settings
and inaccessible isolated lock/snapshot storage.

The runtime configuration was corrected without changing
collector implementation or rotating existing security keys.
Collector environment, executable and storage preflight passed.

Actual full collection started with two concurrent workers.

Verified interim evidence:
- EgyIncs courses: completed.
- Run ID: baf7c358-06dd-4116-92b3-530e82d34752.
- EgyIncs jobs: running at the observed checkpoint.
- Wuzzuf: running at the observed checkpoint.
- Three new Bronze runs, one completed, two running.

This is an interim observation, not final collection acceptance.
All seven units must complete and finalize successfully.
Partial runs must not advance incremental checkpoints or
authorize operational downstream publication.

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
| RUNTIME_VALIDATION_STATUS | PASSED_EXISTING_STARTUP_ONLY |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | NOT_ACCEPTED |
| GIT_DELIVERY_STATUS | PENDING_PR |

### Disposable runtime checkpoint, 2026-12-10

The isolated Airflow metadata catalog showed zero unpaused DAGs and zero DAG runs. The new warehouse contains zero Bronze runs and listings. The real six-unit evidence function rejected empty input. Live collection was outside the scope of this execution.
