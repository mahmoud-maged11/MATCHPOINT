# WS06-P05 - Backend Integration Acceptance

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | INCOMPLETE_BLOCKED_TOOLCHAIN |
| STATIC_VALIDATION_STATUS | NOT_RUN |
| UNIT_TEST_STATUS | NOT_RUN |
| INTEGRATION_TEST_STATUS | NOT_RUN |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | DOCUMENTED_PENDING_EXECUTION |

## 11. Git delivery

- Documented in `feature/ws07-p05-analytics-acceptance`.
