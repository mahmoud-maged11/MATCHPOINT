# WS06-P05 - Backend Integration Acceptance

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Document the end-to-end backend stack acceptance procedure (SQL Server migrations, PostgreSQL warehouse serving, health checks, and full API suite execution) and record exact workstation blockers preventing execution here.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Learning backend extension prepared in `feature/ws06-p02-recommendations-learning` (`d00c91e`).

## 3. Implementation

No separate code changes in `WS06-P05`; covers integration verification across `MatchPoint.slnx`, Docker Compose services (`postgres`, `sqlserver`, `warehouse-init`, `backend`), and health endpoints (`/health`, `/health/data-freshness`).

## 4. Problems and causes

- `.NET 10 SDK` is not installed (`dotnet --list-sdks` returned empty; only .NET runtimes are present).
- `Docker` / `Docker Compose` is not installed (`docker` command not recognized; `C:\Program Files\Docker` does not exist).
- `feature/ws06-p00-security-followup` worktree from the prior workstation was not present on this machine.

## 5. Solutions and rejected approaches

- Documented the exact execution gap and marked all Section 21 runtime/live/test statuses as `NOT_RUN` / `NOT_EXECUTED` rather than fabricating acceptance results.

## 6. Reproducible validation commands

```powershell
cp .env.example .env
# Populate POSTGRES_PASSWORD, SQLSERVER_SA_PASSWORD, CLICKHOUSE_PASSWORD, JWT_SECRET_KEY (>= 32 bytes)
docker compose up -d postgres sqlserver
cd backend
dotnet ef database update --project src/MatchPoint.Infrastructure --startup-project src/MatchPoint.Api
dotnet test MatchPoint.slnx
cd ..
docker compose up -d --build backend
curl http://localhost:8080/health
curl http://localhost:8080/health/data-freshness
```

## 7. Actual evidence

- Toolchain checks executed on 2026-12-10:
  - `dotnet --list-sdks`: empty (no SDKs installed).
  - `docker --version`: CommandNotFoundException.
- All backend runtime and integration commands: `NOT_RUN` / `NOT_EXECUTED`.

## 8. Security

- API startup requires `Jwt__SecretKey` (>= 32 UTF-8 bytes); `appsettings.json` intentionally ships an empty `SecretKey`.

## 9. Limitations and handoff

- Install .NET 10 SDK, `dotnet-ef`, and Docker Desktop, merge `feature/ws06-p02-recommendations-learning`, then execute the commands in Section 6 and record actual counts and HTTP responses.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_65_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_37_SHARED_SUITE |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED_API |
| LIVE_EXECUTION_STATUS | PASSED_SCOPED_AUTH_PROFILE |
| OPERATIONAL_ACCEPTANCE_STATUS | PARTIAL_ISOLATED_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Documented in `feature/ws07-p05-analytics-acceptance`.

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Release build passed. All 65 unit and 37 integration tests passed across compatible executions. The integrated API started on an isolated SQL Server catalog. Protected endpoint returned 401. Live profile acceptance passed 21/21 checks. Live browser authentication also passed.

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

Complete warehouse and ClickHouse connectivity, full health and freshness checks, real data endpoint acceptance and final integrated deployment.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
