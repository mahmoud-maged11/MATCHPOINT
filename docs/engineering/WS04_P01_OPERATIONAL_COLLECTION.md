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