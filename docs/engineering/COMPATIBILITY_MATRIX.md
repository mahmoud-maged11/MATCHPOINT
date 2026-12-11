# Current Compatibility Checkpoint

Date: 2026-12-08.

The historical evidence below is retained for provenance and does
not define the current operational configuration.

| Component | Current evidence | Acceptance |
|---|---|---|
| PostgreSQL | 16.16; migrations 001-010 | Scoped runtime verified |
| dbt Core | 1.12.7 | Runtime verified |
| dbt PostgreSQL adapter | 1.11.0 | Runtime verified |
| Warehouse Python | 3.12.16 | Runtime verified |
| Collector Python | 3.12.16 in isolated acceptance image | Scoped runtime verified |
| Warehouse | 6 seeds, 44 models, 20 Gold tables | Scoped acceptance |
| dbt quality | 508 tests passed at WS02-P02 | Accepted baseline |
| Source policy | 6 active sources, 7 collection units | Scoped acceptance |
| Data contract | 3.0.0; content hash version 1 | Verified |
| Surrogate keys | Version 2 | Warehouse verified; downstream continuity pending |
| ClickHouse | Compose declares 25.8 | Current runtime acceptance pending |
| Loader | Gold inventory matches 20/20 | Static inventory only |
| Airflow | Historical runtime evidence retained | Current integrated acceptance pending |
| Backend | ASP.NET Core, net10.0 | Current integrated acceptance pending |

See WS01 and WS02 phase documents for exact evidence and limitations.

---

## Historical compatibility evidence

# Compatibility Matrix

As of 2026-12-04. Runtime facts are labeled separately from pinned declarations.

| Component/tool | Declared or image version | Verified runtime evidence | Environment | Status |
|---|---|---|---|---|
| Airflow | Image `apache/airflow:3.3.2-python3.12` | Airflow 3.3.2, Python 3.12.14; isolated scheduler parsed the production DAG | Airflow container | Verified |
| Collector | Requirements pin Python packages; intended Python 3.12 | Python 3.12.14, pytest 9.2.0; dedicated `/opt/collectors-venv`; focused coverage and seven-source completeness set: 230 passed, 0 failed | Collector venv in `matchpoint-phase2-airflow:runtime-v3` | Runtime verified |
| dbt Core / adapter | 1.12.7 / 1.11.0 | No current runtime version recheck | Dedicated dbt venv | Declared, runtime unverified |
| ClickHouse Loader | clickhouse-connect 0.15.1 | Python 3.12.14, `matchpoint-phase2-airflow:runtime-v3`, `/opt/loader-venv`; 57 unittest cases passed from current read-only mounted source | Loader venv | Runtime verified; client version pin declared |
| Collector test suite | pytest pin in `scrapers/requirements.txt` | Python 3.12.14, pytest 9.2.0, `/opt/collectors-venv`; four focused files: 103 passed, 16 skipped offline | Collector venv | Verified |
| PostgreSQL | Compose service image PostgreSQL 16; runtime version not rechecked here | Existing isolated service and Collector connection used | Database service | Declared |
| ClickHouse | Existing isolated service; exact image version not rechecked | Previously verified active release and 20-table parity evidence | Database service | Historical acceptance evidence |
| .NET / ASP.NET Core | Target `net10.0`; package versions in project files | Runtime version not rechecked here | Backend container | Declared |
| PowerShell | Host shell | PowerShell 5.1.26100.9818; explicit argument arrays used for Docker | Windows host | Verified |
| Git | Repository worktree | Branch `delivery/phase2`, checkpoint `83f80be` | Windows host | Verified |
| Docker | Existing image `matchpoint-phase2-airflow:runtime-v3` | Docker CLI 29.8.0; disposable offline Collector test container with current read-only source mounts | Host/container platform | Verified |
| Frontend tooling | No package manifest found in current checkout | Not verified | Host | Unverified/not identified |

Do not infer compatibility from declared pins alone. Update runtime evidence after a relevant, authorized check.

WS01 Phase 2 follow-up (2026-12-04): the dedicated Collector runtime passed the directly affected Devpost module (83 passed, 0 failed) against a SHA-256-verified read-only source mount. A bounded online probe classified one `missing_description` source record without persistence. An isolated PR #5 conflict resolution passed Docker Compose configuration parsing and Dockerfile build-check; no image build or service execution was performed. These checks verify configuration syntax and source-level behavior, not full runtime or source-wide coverage.

### WS01 listing coverage compatibility checkpoint - 2026-12-06

The existing dedicated Collector runtime supported isolated,
read-only live listing diagnostics for the active source scopes.

Six of eight collection units passed scoped listing coverage.
EgyIncs jobs completed segmented traversal with an unresolved
cross-segment identity and snapshot limitation.
UN Volunteers remains deferred until 2026-12-11.

These diagnostics do not certify production extraction, scheduled
Airflow execution, database persistence, or downstream publication.

No host dependency installation or production configuration
change was required.

## WS03-P00 loader compatibility - 2026-12-08

| Component | Validated version or result |
|---|---|
| Python | 3.12.14 |
| PostgreSQL | 16.16 |
| ClickHouse | 25.8.33.6 |
| clickhouse-connect | 0.9.2 |
| psycopg2-binary | 2.9.13 |
| python-dotenv | 1.2.4 |
| Rebuilt loader regression | 70/70 passed |
| Final image dependency metadata | Matches acceptance image |
| Actual Gold schema | 20 tables, 284 columns |
| Bounded roundtrip | 4679 rows, 20/20 tables passed |

Direct dependencies are pinned. Full transitive locking and
final-image database roundtrip remain unverified.
Publication and consumer acceptance are separate gates.

## WS03-P01 publication compatibility - 2026-12-08

| Component | Validated result |
|---|---|
| Final P00 image with mounted P01 source | Passed |
| PostgreSQL read-only Gold extraction | Passed |
| ClickHouse Atomic release publication | Passed |
| Protected rollback and recovery | Passed |
| Release integrity | 3 releases, 60 tables, 14037 rows |
| Publication audit reconciliation | Passed |
| Loader regression | 79/79 passed |
| Operational source eligibility | 0/7 eligible; full coverage pending |

The P01 source was tested using the final P00 runtime image.
Final runtime image rebuilt; dependency metadata parity, imports and mounted-source syntax passed. Source remains externally mounted by design.

## WS03-P02 consumer compatibility - 2026-12-08

- PostgreSQL 16.16 and ClickHouse 25.8.33.6: bounded parity passed.
- Python 3.12.14 and clickhouse-connect 0.9.2: serving runtime passed.
- .NET SDK 10.0.404 and Microsoft.Extensions.Http 10.0.12:
  build, unit tests and analytical runtime passed.
- SQL Server 2022: isolated application migration verified.
- PostgreSQL analytical fallback: 11/11 endpoints and KPI checks.
- ClickHouse release evidence: verified.
- Operational source policy: six sources and seven collection units.
- Power BI serving contract: 15/15 views validated.
- Power BI Desktop and ODBC runtime: acceptance pending.
- Production serving orchestration: integration pending.
- Full operational coverage: not established by bounded acceptance.


## WS04-P00 runtime compatibility - 2026-12-08

| Component | Verified evidence |
|---|---|
| PostgreSQL | 16.16; migrations 001-010 |
| Warehouse integrity | Six Bronze fingerprints; 25/25 identity comparisons |
| dbt Core / adapter | 1.12.7 / 1.11.0 |
| Persistent dbt | 6 seeds, 44 models, 508 tests passed |
| ClickHouse | 25.8.33.6; scoped privileges verified |
| Airflow base | apache/airflow:3.3.2-python3.12 |
| Airflow regression | 140/140 passed |
| Final image | 19/19 checks passed |
| Permanent services | 3/3 healthy; exact image identity |
| Scheduler integration | 9/9 passed |
| DAG inventory | Two DAGs; zero import errors |
| Runtime provenance | Mandatory SHA-256 manifest |
| Operational pipeline | Full collection, scheduling and publication pending |

See WS04_P00_AIRFLOW_RUNTIME_INTEGRATION.md for detailed
scope, provenance, execution evidence and limitations.

## WS04-P01 operational collection compatibility - 2026-12-08

- Shared collection limits implemented.
- Six collectors updated.
- Legacy timestamp checkpoint compatibility implemented.
- Canonical modified_gmt writes preserved.
- SQL CAS supports legacy and canonical JSON keys.
- Regression: 270/270 passed.
- Python syntax: passed.
- Security pattern findings: zero.
- Diff check: passed.
- Persistent database CAS acceptance: pending.
- Live collection and Airflow runtime acceptance: pending.

See WS04_P01_OPERATIONAL_COLLECTION.md.

## WS06-P00 backend compatibility checkpoint - 2026-12-09

- ASP.NET Core net10.0: solution build passed.
- EF Core SQL Server 10.0.12: 26 relational integration tests passed.
- SQL Server 2022: actual application migration and persistence verified.
- Backend unit regression: 57 passed.
- PostgreSQL serving identity: 20 Gold reads passed, zero writable relations.
- Live authentication: 25 HTTP assertions passed in isolation.
- Frontend authentication contract and CORS verified.
- Production identity, analytical integration and final delivery remain pending.


## WS06-P00 final acceptance checkpoint - 2026-12-09

## WS04/WS05 integration execution checkpoint - 2026-12-09

- Candidate active scope: five sources, six collection units; Forasna remains
  historical analytics only.
- Focused source-mounted regression: 212 passed, including active-release
  readiness and provenance fixture tests. Existing packaged image manifest
  verification passed; it is not the current candidate image.
- Existing scheduler: zero DAG import errors; both DAGs paused; zero runs.
- Actual downstream execution: blocked because approved scoped isolated
  database and backend target configuration is not provisioned in Scheduler.
- ClickHouse publication pointer and rollback remain protected. Stable Power
  BI serving cutover is blocked until release pinning across independent
  queries is supported and tested.
- No permanent data writes, scraping, or production changes occurred.
- See the six WS04/WS05 phase checkpoints and WS05-P02 for exact statuses.

- Dependency audit: six projects, zero reported vulnerabilities.
- Isolated runtime recovery: PASSED.
- Expired JWT rejection and valid-token control: PASSED.
- Historical record survival after restart: PASSED_SCOPED.
- Isolated operational acceptance: ACCEPTED_SCOPED_ISOLATED.
- Production and full-system integration remain separate gates.

## WS07-P00 frontend compatibility - 2026-12-09

- Node.js 26.14.0; npm 11.21.3.
- React Router DOM 7.18.7; Zod 4.6.7.
- Vite 8.4.2; Vitest 5.1.2.
- React Hook Form resolvers 7.0.12; Vite React plugin 6.3.1.
- Manifest, lockfile and installed version parity verified.
- Build passed; 36 tests passed; five served asset hashes matched.
- Isolated ASP.NET Core authentication compatibility verified.
- Production deployment remains a separate acceptance gate.

## WS06-WS07 integrated candidate - 2026-12-10

| Component | Verified evidence | Scope |
|---|---|---|
| Backend SDK/runtime | .NET 10 Docker images; Release build passed | Isolated candidate |
| SQL Server | SQL Server 2022; relational integration and profile persistence passed | Isolated catalogs |
| Backend tests | 65 unit and 37 integration tests passed | Shared regression suites |
| Node.js | 26.14.0 | Frontend build and tests |
| npm | 11.21.3 | Existing dependency tree |
| Frontend build | Production build passed | Existing artifact |
| Frontend tests | 35 unit and 15 mocked browser tests passed | Shared regression suites |
| Live browser | One authentication test; seven stages passed | Real API and isolated SQL Server |
| Live profile | 21/21 real HTTP checks passed | Persistence and account isolation |
| PostgreSQL Gold | Current candidate connectivity not exercised | Pending serving handoff |
| ClickHouse | Current candidate connectivity not exercised | Pending serving handoff |
| Production deployment | Not yet validated | Pending |

No dependency upgrades were performed during candidate integration.
Warehouse repository fixtures do not establish live serving compatibility.
Earlier compatibility and audit results remain historical checkpoints.
