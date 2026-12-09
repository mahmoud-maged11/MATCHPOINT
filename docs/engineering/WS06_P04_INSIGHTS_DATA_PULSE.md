# WS06-P04 - Insights and Data Pulse

Date: 2026-12-10

## 1. Goal and scope

Verify the existing backend Insights (8 endpoints) and Data Pulse (3 endpoints) implementation on `main` (`0c79319`), along with ClickHouse vs PostgreSQL configuration behavior.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Inspected files: `docker-compose.yml`, `backend/src/MatchPoint.Api/Controllers/InsightsController.cs`, `DataPulseController.cs`, `HealthController.cs`.

## 3. Implementation

Existing on `main`:
- `InsightsController`: `overview`, `skills`, `organizations`, `categories`, `locations`, `trends`, `work-modes`, `sources`.
- `DataPulseController`: `GET /api/v1/data-pulse`, `GET /api/v1/data-pulse/sources`, `GET /api/v1/data-pulse/freshness`.
- `docker-compose.yml` omits `ClickHouse__*` backend environment variables, so `ClickHouse:Enabled` defaults to false and PostgreSQL repositories (`PostgresInsightsRepository`, `PostgresDataPulseRepository`) serve these endpoints.

## 4. Problems and causes

- .NET 10 SDK and Docker are absent on this machine, preventing runtime execution against PostgreSQL or ClickHouse.
- `docker-compose.yml` uses `CLICKHOUSE_DB` for the `clickhouse` container while `ClickHouseAnalyticsClient` reads `CLICKHOUSE_DATABASE` as environment fallback (flagged as `MP-REMAIN-005` in `KNOWN_ISSUES_INDEX.md`).

## 5. Solutions and rejected approaches

- Retained the existing PostgreSQL/ClickHouse dual-repository design untouched.

## 6. Reproducible validation commands

```powershell
cd backend
dotnet test MatchPoint.slnx
```

## 7. Actual evidence

- Inspected `docker-compose.yml` and backend source files on `main` (`0c79319`).
- `dotnet test MatchPoint.slnx` and live endpoint checks: `NOT_RUN` / `NOT_EXECUTED`.

## 8. Security

- Insights and Data Pulse read-only queries use serving database roles and eligibility filters.

## 9. Limitations and handoff

- Confirm ClickHouse vs PostgreSQL mode during the live Docker run (`WS06-P05`) and map `CLICKHOUSE_DATABASE` explicitly if enabling ClickHouse.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_ON_MAIN |
| STATIC_VALIDATION_STATUS | NOT_RUN |
| UNIT_TEST_STATUS | NOT_RUN |
| INTEGRATION_TEST_STATUS | NOT_RUN |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | MERGED_ON_MAIN_PRE_WS06_P00 |

## 11. Git delivery

- Code already delivered on `main` (`0c79319`).
- Documentation added on `feature/ws07-p05-analytics-acceptance`.
