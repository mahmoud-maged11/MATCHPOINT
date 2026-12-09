# WS06-P01 - Profiles and Opportunity Discovery

Date: 2026-12-10

## 1. Goal and scope

Confirm and document the backend profile, taxonomy, and opportunity discovery endpoints on `main` (`0c79319`). No feature rebuild was required because `UsersController`, `TaxonomyController`, `OpportunitiesController`, and `WarehouseOpportunityRepository` already existed on `main`.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Existing backend files inspected: `backend/src/MatchPoint.Api/Controllers/UsersController.cs`, `OpportunitiesController.cs`, `TaxonomyController.cs`, `backend/src/MatchPoint.Infrastructure/Repositories/WarehouseOpportunityRepository.cs`, `backend/src/MatchPoint.Application/DTOs/Opportunities/OpportunityDtos.cs`.

## 3. Implementation

Verified existing implementation on `main`:
- `UsersController`: `GET /api/v1/users/me`, `GET|PATCH /api/v1/users/me/profile`, `GET|POST /api/v1/users/me/skills`, `DELETE /api/v1/users/me/skills/{skillKey}`.
- `TaxonomyController`: `GET /api/v1/skills`, `GET /api/v1/categories`.
- `OpportunitiesController`: `GET /api/v1/opportunities`, `GET /api/v1/opportunities/filters`, `GET /api/v1/opportunities/{id}`, `GET /api/v1/opportunities/{id}/sources`.
- `WarehouseOpportunityRepository`: enforces `fo.is_operationally_eligible = TRUE` on discovery search.

## 4. Problems and causes

- .NET 10 SDK and Docker are not installed on the current Windows workstation (`dotnet --list-sdks` returned empty; `docker` is not recognized), preventing local compilation, unit/integration execution, and live PostgreSQL warehouse verification.

## 5. Solutions and rejected approaches

- Preserved the existing `main` implementation without modification or architectural changes.
- Recorded unexecuted validations honestly as `NOT_RUN` / `NOT_EXECUTED` instead of claiming acceptance from code inspection.

## 6. Reproducible validation commands

```powershell
cd backend
dotnet test MatchPoint.slnx
```

## 7. Actual evidence

- Static/code inspection: `UsersController`, `OpportunitiesController`, `OpportunityDtos.cs`, and `WarehouseOpportunityRepository.cs` present on `main` (`0c79319`).
- `dotnet test MatchPoint.slnx`: `NOT_RUN` (no .NET 10 SDK installed).
- Live PostgreSQL Gold query execution: `NOT_EXECUTED` (Docker/PostgreSQL not running).

## 8. Security

- Per-user endpoints enforce `[Authorize]` and `User.GetRequiredUserId()`.
- Discovery queries filter on `fo.is_operationally_eligible = TRUE`.

## 9. Limitations and handoff

- Run `dotnet test MatchPoint.slnx` and live discovery verification on a machine with .NET 10 SDK and Docker before final sign-off.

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
