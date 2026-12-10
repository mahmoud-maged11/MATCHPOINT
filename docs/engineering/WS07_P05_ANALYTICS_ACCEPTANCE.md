# WS07-P05 - Analytics and Full-Stack Acceptance

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Execute the full two-account live browser journey against the running Docker stack (`postgres`, `sqlserver`, `backend`, `frontend`), fix `frontend/.env.example`, and complete the Section 21 acceptance ledger and phase closure sweep.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Branch: `feature/ws07-p05-analytics-acceptance` (worktree `..\Graduation-Project-WS07-P05`).

## 3. Implementation

- Updated `frontend/.env.example` from `http://localhost:5000` to `http://localhost:5086` (`launchSettings.json` HTTP profile) and documented `http://localhost:8080` (Docker container) and empty value (relative `/api/*` proxied by `frontend/nginx.conf` to `backend:8080`).
- Updated `docs/engineering/PHASE_ACCEPTANCE_LEDGER.md` and `docs/engineering/KNOWN_ISSUES_INDEX.md`.
- Created closure documents `WS06_P01` through `WS06_P05` and `WS07_P01` through `WS07_P05`.

## 4. Problems and causes

- `.NET 10 SDK` and `Docker` / `Docker Compose` are not installed on this workstation, blocking the live stack startup, EF Core migrations, `dotnet test MatchPoint.slnx`, and the two-account live browser walkthrough.
- `warehouse-init` vs PostgreSQL backup restore and `CLICKHOUSE_DATABASE` vs `CLICKHOUSE_DB` remain marked `NEEDS-CONFIRMATION` in `KNOWN_ISSUES_INDEX.md`.

## 5. Solutions and rejected approaches

- Documented all verified work honestly and recorded unexecuted live checks as `NOT_RUN` / `NOT_EXECUTED` per Section 21 policy.

## 6. Reproducible validation commands

```powershell
# Bring up stack after installing .NET 10 SDK, dotnet-ef, and Docker Desktop:
cp .env.example .env
docker compose up -d postgres sqlserver
cd backend
dotnet ef database update --project src/MatchPoint.Infrastructure --startup-project src/MatchPoint.Api
cd ..
docker compose up -d --build backend
curl http://localhost:8080/health
curl http://localhost:8080/health/data-freshness
docker compose up -d --build frontend
```

## 7. Actual evidence

- `frontend/.env.example` updated and checked against `frontend/nginx.conf` (`backend:8080`) and `backend/src/MatchPoint.Api/Properties/launchSettings.json` (`http://localhost:5086`).
- Full two-account live browser journey: `NOT_EXECUTED` (Docker and .NET 10 SDK absent on workstation).

## 8. Security

- No secrets or `.env` files committed.

## 9. Limitations and handoff

- Merge the five feature branches (`WS07-P01`, `WS06-P02`, `WS07-P03`, `WS07-P04`, `WS07-P02`) into `main`, bring up the Docker Compose stack on a machine with .NET 10 SDK and Docker, run the two-account live browser walkthrough, and update `WS06-P05` / `WS07-P05` with captured evidence.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_35_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_15_MOCKED_BROWSER_SHARED |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED_FULLSTACK |
| LIVE_EXECUTION_STATUS | PASSED_AUTH_BROWSER_1 |
| OPERATIONAL_ACCEPTANCE_STATUS | PARTIAL_ISOLATED_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Branch: `feature/ws07-p05-analytics-acceptance`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Frontend production build passed. All 35 unit tests and 15 mocked browser tests passed across compatible executions. One real Chromium authentication test passed all seven stages using the integrated backend and isolated SQL Server. Verified registration, login, logout, session persistence, route protection and account isolation.

### Shared validation evidence

- Backend: Release build passed; 65 unit and 37 integration tests passed.
- Frontend: production build passed; 35 unit tests and 15 mocked browser tests passed.
- Live browser: one authentication and account-isolation test passed.
- Live profile API: 21 independent acceptance checks passed.
- Total: 153 successful tests plus 21 operational profile checks.
- Results are aggregated from compatible executions, not a single test run.
- Shared suite counts are not exclusive phase-specific test counts.
- Warehouse fixtures and mocked browser responses do not establish live data acceptance.

### Runtime and reproducibility

- Backend SDK/runtime: .NET 10 Docker images.
- Application database: isolated SQL Server 2022.
- Frontend toolchain: Node.js 26.14.0 and npm 11.21.3.
- Backend validation: dotnet build MatchPoint.slnx --configuration Release; targeted dotnet test executions against isolated test catalogs.
- Frontend validation: npm run build; npm test; Playwright using playwright.config.ts and playwright.live.config.ts.
- Live browser validation used the existing production artifact with a loopback preview proxy to the isolated API.
- No permanent database access, destructive database operations, dependency upgrades or Airflow/Power BI changes were performed.
- No credentials or session token values are included in this document.

### Remaining operational acceptance

Real browser profile editing, complete data-backed user journey, dashboard analytics, Insights, Data Pulse, production deployment and final application acceptance.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
