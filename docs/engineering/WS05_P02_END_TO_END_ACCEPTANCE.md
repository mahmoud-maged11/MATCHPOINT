# WS05-P02: Full End-to-End Pipeline Acceptance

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

1. Complete and finalize all seven current collection units.
2. Validate the exact persisted operational handoff.
3. Execute the actual Airflow upstream/downstream integration.
4. Verify protected transformation and publication.
5. Verify the new active release and its operational evidence.
6. Verify backend consumption of that exact release.
7. Verify production-compatible Power BI serving integration.
8. Verify recovery, security, data integrity and delivery.

Do not reuse historical or partial runs as fresh operational
evidence. Do not publish incomplete coverage as successful
operational acceptance.

Final production deployment, scheduler execution and complete
end-to-end acceptance remain pending.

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
| UNIT_TEST_STATUS | PASSED_SCOPED |
| INTEGRATION_TEST_STATUS | PASSED_COMPONENTS |
| RUNTIME_VALIDATION_STATUS | PASSED_COMPONENTS |
| LIVE_EXECUTION_STATUS | PENDING_END_TO_END |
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

### Remaining acceptance gates

- Packaged runtime rebuild and Scheduler execution.
- Actual authentication using dedicated warehouse runtime accounts.
- Complete fresh collection evidence for all six active units.
- Operational publication and release metadata view.
- Final end-to-end acceptance and GitHub PR delivery.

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
