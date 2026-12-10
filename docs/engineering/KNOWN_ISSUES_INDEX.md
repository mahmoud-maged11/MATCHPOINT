# Current Known Issues

Date: 2026-12-08.

Historical issue statuses below describe their original checkpoints.

| ID | Issue | Status |
|---|---|---|
| MP-CURRENT-001 | Full source coverage | Bounded acceptance only |
| MP-CURRENT-002 | Bayt and UN Volunteers | Excluded from active collection; history retained |
| MP-CURRENT-003 | Mixed active/retired canonical eligibility | Additional runtime case pending |
| MP-CURRENT-004 | Surrogate key and saved-ID continuity | Downstream verification pending |
| MP-CURRENT-005 | ClickHouse type_for has two definitions | Static finding; behavior review required |
| MP-CURRENT-006 | Scheduled Airflow integration | Current runtime acceptance pending |
| MP-CURRENT-007 | Date-only backend filtering and sorting | Consumer compatibility review required |
| MP-CURRENT-008 | Fresh clone end-to-end execution | Pending |
| MP-CURRENT-009 | Historical roadmap phase count | Reconciliation pending |
| MP-CURRENT-010 | Stable rejection fingerprint key provisioning | Deployment verification pending |
| MP-WS06-P00-001 | Initial runtime access and SQL Server test-source restrictions | RESOLVED through authorized host execution; 26 SQL Server integration tests passed |
| MP-WS06-P00-002 | Source-controlled development SQL Server/PostgreSQL/JWT values removed; deployments must provide external configuration | ACTION REQUIRED before API startup |

---

## Historical issue evidence

# Known Issues Index

Detailed records live in `troubleshooting/`. Status reflects available evidence on 2026-12-04.

| ID | Title | Component | Status |
|---|---|---|---|
| MP-WS01-001 | PostgreSQL Collector role cannot classify Gold/application records | PostgreSQL roles | BLOCKED for live aggregate classification; expected privilege separation |
| MP-P3-001 | Scheduled acceptance collection readiness failed | Airflow/Collector | OPEN; failed units: Forasna, NTI, EgyIncs jobs; no new acceptance authorized |
| MP-ENV-001 | Airflow CLI argument placement during supervisor startup | Airflow container | FIXED; override now uses shell entrypoint; startup health was observed |
| MP-ENV-002 | Collector database driver differs from psycopg2 | Collector venv | VERIFIED; use installed psycopg 3 |
| MP-CH-TEST-001 | Loader test import failed from repository root on host Python | Loader tests | VERIFIED; run unittest discovery from mounted Loader directory in `/opt/loader-venv` |
| MP-WS01-002 | Bayt active Collector routing removed | Collector CLI/config/locks | VERIFIED; seven-source/eight-unit contract and active Bayt branch removal covered by focused suite |
| MP-WS01-003 | Stale Bayt fixtures and read-only test lock path | Collector tests | VERIFIED; fixtures now align with seven sources and Collector locks use temporary test storage |
| MP-WS01-004 | Exhaustive coverage certification incomplete | WS01 source coverage | OPEN; six of eight units verified within declared listing scopes; EgyIncs jobs completed segmented traversal with cross-segment limitations; UN Volunteers deferred until 2026-12-11; production extraction acceptance remains separate |
| MP-WS01-005 | Coverage summary did not distinguish bounded completion from source exhaustion | Collector CLI reporting | VERIFIED; allowlisted coverage report now states bounded/exhausted-in-declared-scope/incomplete/not-started/unverified and is covered by 230 isolated tests |
| MP-WS01-006 | Devpost multi-unit diagnostic summary was not captured | Collector diagnostic runtime | VERIFIED for the source: corrected single-unit run emitted both status scopes; old temporary log container was unavailable during final inspection, with no source retry |
| MP-WS01-007 | Devpost rejected-record category absent from retained aggregate evidence | Collector coverage | VERIFIED; one `missing_description` source record was rejected, 83 affected tests passed, and both declared listing scopes were traversed to observed exhaustion; detail extraction remains bounded |
| MP-INT-001 | PR #5 Compose conflict omitted retained SQL Server named-volume declaration | Isolated PR compatibility | FIXED in isolated worktree; read-only Compose parsing passes; no services started |

## WS03-P00 runtime findings - 2026-12-08

- RESOLVED: standalone PowerShell guard variables were missing.
  Self-contained execution blocks corrected the invocation.
- RESOLVED: Docker metadata inspection failed with exit 64.
  Separate inspections passed without weakening isolation.
- RESOLVED: dotenv historical-version mismatch. Version 1.2.4
  passed functional and regression validation and was pinned.
- OPEN: specialized dependency vulnerability assessment unavailable.
- OPEN: complete transitive dependency and base-image locking.
- OPEN: retain a reusable database roundtrip acceptance harness.
- DEFERRED TO WS03-P01: full loader publication, coverage,
  reconciliation, activation and rollback acceptance.
- DEFERRED TO WS03-P02: backend and Power BI consumer acceptance.

## WS03-P01 publication findings - 2026-12-08

- RESOLVED_SCOPED: post-activation audit failure classification
  and active-release audit reconciliation.
- RESOLVED: fake pointer metadata was not moved during rename.
- RESOLVED: PowerShell patching variable scope mismatch.
- VERIFIED: protected publication, rollback, ownership recovery
  and bounded release content integrity.
- OPEN: full operational publication with seven eligible units.
- OPEN: network-partition and database-crash audit failure scenarios.
- OPEN: audit reconciliation for non-active retained releases.
- RESOLVED: incorrect Docker build context; final runtime rebuild passed.
- OPEN: reusable full publication acceptance harness.
- DEFERRED TO WS03-P02: backend and Power BI consumer acceptance.

## WS03-P02 consumer integration findings - 2026-12-08

- RESOLVED: ClickHouse source endpoints included inactive sources.
  Warehouse eligibility predicates now match PostgreSQL.
- RESOLVED: successful collection freshness included inactive sources.
  Eligibility filtering and NULL-preserving aggregation verified.
- RESOLVED: recovered backend HTTP dependency and internal test
  accessibility compatibility.
- RESOLVED_SCOPED: release-specific serving provisioning,
  concurrency protection and partial provisioning recovery.
- OPEN: production-safe serving lifecycle and readiness integration
  with downstream orchestration.
- OPEN: Power BI Desktop connectivity, semantic model refresh and
  dashboard acceptance.
- OPEN: complete operational source coverage and full-volume
  end-to-end acceptance.
- LIMITATION: PostgreSQL fallback is configuration-selected;
  automatic outage failover is not implemented.


## WS06-P00 remaining acceptance gates - 2026-12-09

| ID | Issue | Status |
|---|---|---|
| MP-WS06-P00-003 | Production database identity and migration privilege separation | PENDING_DEPLOYMENT_VALIDATION |
| MP-WS06-P00-004 | Expired JWT and restart persistence | RESOLVED_SCOPED; historical record survival verified |
| MP-WS06-P00-005 | Full analytical and system integration | DEFERRED_TO_INTEGRATION_ACCEPTANCE |
| MP-WS06-P00-006 | Dependency security audit | RESOLVED; six projects audited, zero reported findings |
| MP-WS06-P00-007 | Isolated runtime stopped after prior acceptance | RESOLVED; three containers recovered and API health HTTP 200 |

## WS07-P00 frontend issues - 2026-12-09

- MP-WS07-P00-001: Missing shared utility and ignore rule. RESOLVED.
- MP-WS07-P00-002: Session and account-cache isolation. RESOLVED within tested scope.
- MP-WS07-P00-003: Dependency audit findings. RESOLVED at the recorded audit checkpoint.
- MP-WS07-P00-004: Browser test separation and missing live guard. RESOLVED.
- MP-WS07-P00-005: Generated validation artifact tracking risk. RESOLVED.
- MP-WS07-P00-006: Production frontend integration. PENDING separate acceptance.

## Remaining work and live acceptance findings - 2026-12-10

| ID | Issue | Status |
|---|---|---|
| MP-REMAIN-001 | Local workstation lacks .NET 10 SDK (`dotnet --list-sdks` empty) and Docker/Docker Compose | OPEN; blocks `dotnet test MatchPoint.slnx`, `dotnet ef database update`, and full Docker stack run (`WS06-P02` tests, `WS06-P05`, `WS07-P05`) |
| MP-REMAIN-002 | Prior local-only worktrees `Graduation-Project-WS06-P00-Security` and `Graduation-Project-WS07-P01` were absent on this machine | `WS07-P01` rebuilt fresh on `feature/ws07-p01-profile-dashboard`; `feature/ws06-p00-security-followup` remains absent here |
| MP-REMAIN-003 | `frontend/.env.example` pointed to `http://localhost:5000` instead of `5086` (`launchSettings.json`) or `8080` (Docker container) | FIXED on `feature/ws07-p05-analytics-acceptance` |
| MP-REMAIN-004 | Warehouse provisioning order between `docker-compose.yml` `warehouse-init` dbt service and PostgreSQL backup restore (`backend/docs/setup.md`) | NEEDS-CONFIRMATION during live Docker stack run |
| MP-REMAIN-005 | ClickHouse env mismatch (`ClickHouseAnalyticsClient.cs` fallback `CLICKHOUSE_DATABASE` vs `.env.example` `CLICKHOUSE_DB`; backend Compose service omits `ClickHouse__*` vars so PostgreSQL fallback is active) | NEEDS-CONFIRMATION if ClickHouse consumer path is enabled in Docker |
