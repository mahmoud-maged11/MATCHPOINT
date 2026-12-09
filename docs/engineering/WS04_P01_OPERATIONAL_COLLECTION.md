# WS04-P01: Operational Collection and Checkpoint Compatibility

Date: 2026-12-08

## 1. Objective
Implement bounded collection limits, pagination correctness and backward-compatible incremental checkpoints.

## 2. Provenance
Branch: feature/ws04-p01-operational-collection.
Baseline: bf8829baab3f4a0e25909e7bdc816a26741ff517.
WS04-P00 was merged through PR #28.

## 3. Implementation
Created shared collection limit helpers.
Updated Devpost, EgyIncs, Forasna, ITIDA, NTI and Wuzzuf API.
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
