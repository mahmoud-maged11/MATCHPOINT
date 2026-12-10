# WS07-P05 - Analytics and Full-Stack Acceptance

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | INCOMPLETE_BLOCKED_TOOLCHAIN |
| STATIC_VALIDATION_STATUS | NOT_RUN |
| UNIT_TEST_STATUS | NOT_RUN |
| INTEGRATION_TEST_STATUS | NOT_RUN |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws07-p05-analytics-acceptance`
