# WS03-P02: Analytical Consumer Integration and Scoped Acceptance

Date: 2026-12-08
Branch: feature/ws03-p02-consumer-integration
Baseline: 650b7ca33cf8f9d64d75320ce13e8f5049a8ae53
Prerequisite: WS03-P01, merged and verified through PR #26.

## 1. Objective and scope

Integrate immutable ClickHouse analytical releases with backend
consumers and establish the serving contract required by Power BI.

Preserve PostgreSQL fallback compatibility, historical data,
operational source eligibility and release integrity.

This phase establishes bounded consumer acceptance. Full-volume
pipeline acceptance and Power BI Desktop acceptance remain separate
delivery gates.

## 2. Initial state and provenance

The main branch contained the accepted Gold loader, protected
publication, rollback, reconciliation and release integrity audit.

Historical implementations were inspected before recovery:

- ClickHouse analytics: 865ee6bb137fca0d00f8d899b3b5a8aa56d7d2c0.
- Power BI analytics: c30e0fe27d3ce41c1e21bcca037fbb2b1469d22f.
- Power BI release binding audit: 38bdfd977d06bbc18dbdf564d447e7da8ab1039d.
- Integrated consumer implementation:
  7c482a482cd01e5c54b7c035603813e7a2a8218e.

Six compatible backend files were recovered from the integrated
consumer implementation and verified against their historical blobs.

Historical branches were not merged wholesale. Existing publication
protections and application database architecture were preserved.

## 3. Architecture and verified runtime

PostgreSQL Gold
    -> immutable ClickHouse release tables
    -> release-pinned backend analytical repositories
    -> HTTP analytical API

Immutable ClickHouse release tables
    -> release-specific serving views
    -> Power BI semantic model contract

Verified runtime:

- PostgreSQL 16.16.
- ClickHouse 25.8.33.6.
- Python 3.12.14.
- clickhouse-connect 0.9.2.
- psycopg2-binary 2.9.13.
- python-dotenv 1.2.4.
- .NET SDK 10.0.404.
- Microsoft.Extensions.Http 10.0.12.
- SQL Server 2022 isolated application runtime.

The application database remains SQL Server. PostgreSQL remains
the warehouse and configurable analytical fallback.

## 4. Serving contract implementation

Added clickhouse/contracts/powerbi_views.json.

The contract contains 15 serving views derived from the historical
Power BI semantic model and extended with current eligibility,
source policy, deadline and release coverage fields.

Added:

- clickhouse_loader/serving_views.py
- clickhouse_loader/provision_serving_views.py
- clickhouse_loader/audit_serving_kpis.py

Serving views are bound to immutable release-specific physical
tables rather than mutable unversioned analytical tables.

The acceptance provisioner verifies the publication lock,
active release, source tables and destination isolation.

Existing destinations are rejected. Partial destinations are
retained for diagnosis. Recovery uses a fresh isolated destination.

The provisioner is intentionally acceptance-scoped. Production
serving lifecycle integration is deferred to downstream orchestration.

### Power BI release-binding contract

The immutable views created by this acceptance provisioner are the available
Power BI serving contract. Every semantic-model query must target views pinned
to the same release for a full refresh/query session; consumer rebinding must
occur as a controlled cutover after that release has passed serving checks.
The repository contains no Power BI model implementation that enforces this
binding, and an active-release marker read by one query cannot pin independent
queries. Stable public view lifecycle and Power BI consistency therefore
remain unaccepted until the consumer binding is implemented and tested under
concurrent publication, rollback, and failed cutover.

## 5. Backend implementation

Recovered and integrated the ClickHouse analytical client,
request-scoped release context, analytical repositories and
release evidence middleware.

ClickHouse:Enabled controls analytical repository selection.
PostgreSQL remains available when ClickHouse is disabled.

A single immutable release is pinned per analytical request.
Successful consumption is exposed through the
X-MatchPoint-ClickHouse-Release response header.

The PostgreSQL fallback does not emit ClickHouse release evidence.

Automatic failover during a ClickHouse outage is not implemented
or claimed by this phase.

## 6. Problems, confirmed causes and resolutions

### Source inventory mismatch

PostgreSQL returned six active sources, while ClickHouse returned
eight sources including Bayt and UN Volunteers.

The confirmed cause was missing is_active_collection predicates
in the ClickHouse source repositories.

Both source endpoints now apply the warehouse eligibility policy.
Historical records remain available in the analytical storage layer.

### Successful collection freshness

The ClickHouse overview previously considered successful runs
from inactive sources.

The corrected query joins source eligibility and uses maxOrNull.
This preserves NULL when no eligible successful run exists.

### Backend dependency compatibility

The recovered HTTP client required Microsoft.Extensions.Http
and explicit System.Net.Http availability.

Internal helper tests required friend assembly access.
InternalsVisibleTo was added without widening the public API.

### Deadline representation

Date-only deadlines must not be converted into fabricated exact
timestamps. Reliable calendar dates are exposed separately.

Runtime validation confirmed that unreliable date-only values
remain NULL and exact timestamps preserve their intended meaning.

### Serving recovery

Historical provisioning assets were not restored wholesale because
their contracts and protection boundaries differed from current main.

Release-specific serving definitions and guarded provisioning
were implemented against the accepted publication architecture.

## 7. Serving runtime acceptance

Acceptance source: ws03p01_accept.
Acceptance destination: ws03p02_serving.
Pinned release: ws03p01_b_3c2ce384d5db40228cc999de3aa9332a.

Actual results:

- Serving view creation and schema validation: 15/15.
- PostgreSQL and ClickHouse analytical reconciliation: 31/31.
- Executive KPI checks included 12 metrics.
- Canonical opportunities: 20.
- Source listings: 20.
- Active eligible opportunities: 5.
- Active sources: 6.
- Active collection units: 7.
- Total collection runs: 24.
- Completed runs: 15.
- Failed runs: 2.
- Salary reconciliation: two currency/period groups.
- Deadline runtime validation: passed.

Concurrent publication lock protection and existing destination
rejection were verified against actual isolated services.

A controlled application-level provisioning failure retained three
created views. A fresh destination recovered all 15 views.

The original serving destination, source inventory and active
release remained unchanged.

The recovery test did not simulate a genuine server outage.

## 8. Backend runtime acceptance

The backend was published and started against isolated SQL Server,
PostgreSQL and ClickHouse services.

Application database migration verification:

- Initial migration registry entry: 1.
- Application tables: 13.

Actual HTTP acceptance:

- Initial health and analytical requests: 12/12 HTTP 200.
- Analytical release evidence: 11/11.
- PostgreSQL/ClickHouse/API KPI parity: 11/11.
- Category, limit, boolean and source contract checks: 26/26.
- Configured PostgreSQL fallback endpoints: 11/11.
- Fallback KPI parity: 11/11.

After source policy correction:

- Backend unit tests: 57/57, zero failures or skips.
- Static source policy regression tests: 3/3.
- Analytical endpoints: 11/11 HTTP 200.
- Live source policy and regression checks: 23/23.
- Source inventories: six matching active sources.
- Successful collection freshness parity: passed.
- Freshness SQL edge cases: 3/3.
- Original runtime instances and release: preserved.

The freshness edge cases used synthetic rows inside read-only SQL
queries executed against the actual ClickHouse engine.

## 9. Reproducibility and regression

Backend validation commands from the backend directory:

    dotnet restore MatchPoint.slnx
    dotnet build MatchPoint.slnx --no-restore
    dotnet test tests/MatchPoint.UnitTests/MatchPoint.UnitTests.csproj --no-build --no-restore

The source policy regression can be executed from the repository:

    python clickhouse_loader/test_backend_source_policy.py

The serving runtime acceptance modules are:

    clickhouse_loader/test_serving_deadline_runtime.py
    clickhouse_loader/test_serving_protection_runtime.py
    clickhouse_loader/test_serving_recovery_runtime.py

Inspect each runtime module's configuration requirements before
execution. Use only explicitly authorized isolated services.

The accepted WS03-P01 loader implementation was not modified.
Its 79 passing regression tests remain prior compatible evidence,
not newly executed tests for this phase.

## 10. Security and data integrity

- Isolated acceptance services used an internal Docker network.
- No public acceptance service ports were required.
- Warehouse acceptance reads used read-only connections.
- No production analytical release was activated.
- No historical source data was deleted.
- Existing protected release artifacts were preserved.
- Credentials were excluded from diagnostic output.
- NuGet audit covered direct and transitive dependencies.
- No NU1900-NU1905, NU1301 or NU1801 warnings were reported.
- Pre-delivery secret pattern scan: 19 files, zero findings.
- Unexpected changed files: zero.
- Git diff validation: passed.

The secret pattern scan is a scoped safeguard, not proof that
all possible secrets or dependency vulnerabilities are absent.

## 11. Remaining limitations and handoff

Power BI:

- Recover and extend the existing editable PBIP project.
- Bind its semantic model to the 15 release-specific serving views.
- Implement and validate the six required dashboard pages.
- Install or verify the required ClickHouse ODBC connectivity.
- Perform actual Power BI Desktop refresh and visual acceptance.

Downstream orchestration:

- Integrate production-safe serving provisioning and readiness.
- Coordinate serving readiness with release activation and consumers.
- Validate complete operational source coverage.
- Verify failure recovery and rollback across the complete pipeline.

Final integration:

- Verify the official local startup procedure from a fresh main clone.
- Validate representative full-volume analytical data.
- Complete backend, frontend and cloud operational acceptance.

The bounded dataset contains 20 canonical opportunities and does
not establish full operational coverage or production-scale KPIs.

## 12. Acceptance status

IMPLEMENTATION_STATUS: COMPLETE_SCOPED
STATIC_VALIDATION_STATUS: PASSED
UNIT_TEST_STATUS: PASSED_57_OF_57
INTEGRATION_TEST_STATUS: PASSED_SCOPED
RUNTIME_VALIDATION_STATUS: PASSED_ISOLATED
LIVE_EXECUTION_STATUS: PASSED_BOUNDED
OPERATIONAL_ACCEPTANCE_STATUS: ACCEPTED_SCOPED
GIT_DELIVERY_STATUS: PENDING_COMMIT_PUSH_PR

Full operational acceptance: pending downstream orchestration
and final integrated execution.

Power BI Desktop acceptance: pending WS08.

## 13. Git delivery

The phase is based on the verified PR #26 main checkpoint.
Final commit, push, PR merge and post-merge verification must
be recorded using actual Git delivery evidence.
