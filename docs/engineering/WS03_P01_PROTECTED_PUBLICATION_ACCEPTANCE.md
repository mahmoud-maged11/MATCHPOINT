# WS03-P01: Protected Publication and Release Reconciliation

Date: 2026-12-08
Workstream: WS03 - ClickHouse
Branch: feature/ws03-p01-protected-publication
Baseline: 590886e63dc24186e0bd5e7004a91ae792576758
Prerequisite: WS03-P00, merged and verified through PR #25.

## 1. Objective and scope

Validate immutable Gold releases, protected publication, atomic
activation, rollback, concurrency protection, ownership-aware
recovery and publication audit reconciliation.

Acceptance is bounded to an isolated warehouse dataset.
Production publication and full operational source coverage
are not accepted by this phase.

## 2. Initial state and provenance

The main branch already contained the protected Gold loader,
candidate ownership manifests, PostgreSQL advisory locking,
atomic ClickHouse pointer exchange and rollback implementation.

Historical implementations were inspected from:

- origin/delivery/phase2
- feature/clickhouse-integration
- integration/airflow-downstream
- origin/main

Historical audit and provisioning scripts were reviewed.
Direct restoration was rejected because of insufficient isolation
guards, unsafe diagnostic output and potentially destructive SQL.

The existing implementation was preserved and extended.

## 3. Runtime and architecture

Validated runtime:

- Docker Desktop engine: 29.8.0
- Python: 3.12.14
- PostgreSQL: 16.16
- ClickHouse: 25.8.33.6
- clickhouse-connect: 0.9.2
- psycopg2-binary: 2.9.13
- python-dotenv: 1.2.4

Loader image: matchpoint-ws03p00-loader:final.
Updated source was mounted read-only during acceptance.

PostgreSQL acceptance database: mp_ws03_p01_accept.
Cloned from the accepted WS02-P03 warehouse.

ClickHouse acceptance database: ws03p01_accept.
Database engine: Atomic.

Both database containers were isolated on an internal Docker
network without published host ports.

Data flow:

PostgreSQL Gold read-only snapshot
-> type conversion
-> immutable ClickHouse release tables
-> row count, fingerprint and key multiplicity validation
-> candidate validation manifest
-> atomic active-release pointer
-> publication audit manifest.

## 4. Implementation

Added:

- clickhouse_loader/audit_release_integrity.py
- clickhouse_loader/test_publication_audit.py

Updated:

- clickhouse_loader/gold_loader.py
- clickhouse_loader/test_gold_loader.py

The integrity audit uses the existing loader validation logic
and emits bounded metadata rather than raw mismatched values.

The publication audit reconciliation implementation:

- Requires the PostgreSQL publication lock.
- Verifies the active published release.
- Requires all twenty immutable Gold artifacts.
- Repairs a missing publication audit record.
- Uses the active pointer publication timestamp for new records.
- Rejects stale releases and inconsistent or duplicate records.
- Does not reload data or exchange the active pointer.
- Preserves the existing CLI nonzero failure contract.

The active pointer remains the authoritative publication state.
The publication manifest is a separate audit record.

## 5. Problems and root causes

### Post-activation audit failure

The historical loader activated the release before inserting
the publication audit record.

A failure after activation could therefore produce a nonzero
loader result while the release was already active.

The ordering defect was identified through source inspection
and the failure path was reproduced with controlled injection
against real PostgreSQL and ClickHouse instances.

The corrected implementation classifies verified post-activation
audit failures separately through PublicationAuditError and
supports explicit reconciliation under the shared lock.

### Regression fixture mismatch

The first-publication regression initially failed because
FakeClickHouse renamed the pointer table without moving its
stored pointer metadata.

The fake implementation was corrected to preserve pointer
values and timestamps during rename and exchange.

Audit query and insert behavior was added to the fixture.
Production validation was not weakened.

### PowerShell execution issues

Initial readiness and patching attempts encountered invocation
or scope problems.

A separate readiness probe verified the existing container.
The patching scope error was corrected using explicit references.

No accepted database or production release was recreated.

## 6. Protected publication acceptance

Actual isolated database execution verified:

- Diagnostic-only release: 20/20 tables, 4679 rows.
- Diagnostic publication eligibility: false.
- First publication: passed.
- Atomic pointer exchange: passed.
- Stale publisher rejection: passed.
- Duplicate release rejection: passed.
- Concurrent publisher rejection: passed.
- Ineligible operational publication rejection: passed.
- Rollback to release A: passed.
- Rollback to release B: passed.

Operational eligibility preflight found zero eligible units
out of seven required active collection units.

Published bounded releases therefore retained unknown
coverage status. No operational coverage was fabricated.

The exact internal rejection reason of the operational negative
control was not independently captured.

## 7. Ownership and recovery acceptance

Actual PostgreSQL session and ClickHouse artifact execution:

- Wrong owner rejection: passed.
- Unrelated artifact rejection: passed.
- Session loss detection: passed.
- Owned orphan reconciliation: passed.
- Active release protection: passed.
- Retained release protection: passed.
- Protected tables preserved: 60/60.
- Protected row counts preserved: passed.

## 8. Content integrity

Release A:
ws03p01_a_3c2ce384d5db40228cc999de3aa9332a

Release B:
ws03p01_b_3c2ce384d5db40228cc999de3aa9332a

Diagnostic release:
ws03p01_diagnostic_6eb9e501cfbb4c94a4a0a748c8fc4a64

Results:

- Releases validated: 3/3.
- Tables validated: 60/60.
- Total rows: 14037.
- Rows per release: 4679.
- Canonical opportunities per release: 20.
- Content fingerprint parity: passed.
- Row count parity: passed.
- Loader key multiplicity validation: passed.

The integrity audit was read-only and did not modify pointers.

## 9. Audit failure and repair acceptance

Test release:
ws03p01_audit_b83ec0d8b33740eaa6458756e14481c7

A controlled application-level audit insert failure was injected
while using actual PostgreSQL and ClickHouse databases.

Results:

- Fault injection: passed.
- PublicationAuditError classification: passed.
- Active release verification: passed.
- Missing audit confirmation: passed.
- Live audit repair: passed.
- Repeated repair idempotency: passed.
- Stale audit repair rejection: passed.
- Rollback to original release B: passed.
- Previously protected tables preserved: 60/60.
- Previously protected row counts preserved: passed.

The failure was injected programmatically. It was not an
uncontrolled network outage or database server crash.

The fourth release was retained for acceptance evidence.

## 10. Regression and reproducibility

Initial regression: 69/70 passed, one fixture error.
Corrected focused regression: 1/1 passed.
Final regression: 79/79 passed.
Failures: 0. Errors: 0. Skips: 0.

Run from the clickhouse_loader directory in the validated
Python environment:

    python -m unittest test_gold_loader test_publication_audit

Read-only release integrity command:

    python audit_release_integrity.py --release RELEASE_ID --expected-pg-database mp_ws03_p01_accept --expected-ch-database ws03p01_accept

The audit requires the acceptance environment, explicit
database configuration and authorized runtime credentials.

Publication and rollback acceptance used the existing loader
entry function and protected rollback API.

Audit repair uses:

    reconcile_publication_audit(pg, ch, database, release)

The complete temporary fault-injection and orchestration
harnesses were not retained as standalone repository scripts.

## 11. Security and data protection

Scoped source scan: 385 lines, zero secret-pattern findings.
File scope guard: passed.
Git diff whitespace validation: passed.

No accepted PostgreSQL database writes.
No production ClickHouse writes.
No external scraping.
No credentials printed.
No destructive production operations.

Specialized vulnerability assessment remains unavailable.
The local secret-pattern scan is not a comprehensive
security or dependency vulnerability assessment.

## 12. Remaining limitations

- Full operational coverage is not established: 0/7 eligible units.
- Full-volume publication has not been accepted.
- Backend and Power BI consumer acceptance remains pending.
- Final runtime image rebuilt and dependency parity verified; source is mounted read-only by design.
- Audit repair currently targets the active release only.
- Database crash and network-partition fault scenarios remain untested.
- Complete transitive dependency and base-image locking remains open.
- Reusable full publication acceptance harness remains open.

## 13. Acceptance status

IMPLEMENTATION_STATUS: COMPLETE_SCOPED
STATIC_VALIDATION_STATUS: PASSED
UNIT_TEST_STATUS: PASSED_79_OF_79
INTEGRATION_TEST_STATUS: PASSED_ISOLATED
RUNTIME_VALIDATION_STATUS: PASSED_FINAL_RUNTIME
LIVE_EXECUTION_STATUS: PASSED_BOUNDED_DATABASE_EXECUTION
OPERATIONAL_ACCEPTANCE_STATUS: ACCEPTED_SCOPED_FULL_COVERAGE_PENDING
GIT_DELIVERY_STATUS: MERGED_PR_26_VERIFIED

## 14. Final runtime image verification

Image: matchpoint-ws03p01-loader:final.

The first build used an incorrect loader-directory context.
The Dockerfile requires the repository root as build context.

Reproducible build command from the repository root:

    docker build -f clickhouse_loader/Dockerfile.runtime -t matchpoint-ws03p01-loader:final .

Results:

- Image build: passed.
- Python: 3.12.14.
- Direct dependency versions: unchanged.
- Installed dependency metadata fingerprint: identical.
- Dependency fingerprint:
  7f92d5545bbb7fb1b5c0bd5ef04fa113a7d2cf4038dc646d91785a2f19bc42e1
- pip check: passed.
- Four Python source syntax checks: passed.
- Audit reconciliation import: passed.
- Gold table contract: 20 tables.

The image supplies runtime dependencies. Application source is
mounted read-only rather than embedded in the image.

Prior 79-test regression and isolated database acceptance
evidence is retained because source and dependency versions
remain unchanged. Dependency metadata parity does not establish
byte-identical images.

The complete database acceptance suite was not repeated
against the rebuilt image.

Full operational source coverage remains pending.

## 15. Post-merge verification

- Pull request: #26.
- Phase commit: 3d266371f358a49f4942b354c867664f85a24702.
- Verified main: 650b7ca33cf8f9d64d75320ce13e8f5049a8ae53.
- Commit ancestry: passed.
- Exact file parity: 9/9.
- Git delivery: merged and verified.
- Full operational coverage remains pending.
