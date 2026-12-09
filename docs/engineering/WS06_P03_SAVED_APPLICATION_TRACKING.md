# WS06-P03 - Saved Opportunities and Application Tracking

Date: 2026-12-10

## 1. Goal and scope

Verify the existing backend saved-opportunity and application-tracking implementation on `main` (`0c79319`) without creating duplicate endpoints.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Inspected files: `backend/src/MatchPoint.Api/Controllers/SavedOpportunitiesController.cs`, `backend/src/MatchPoint.Application/DTOs/SavedOpportunities/SavedOpportunityDtos.cs`, `backend/src/MatchPoint.Application/Validators/SavedOpportunityValidators.cs`, `backend/src/MatchPoint.Infrastructure/Services/SavedOpportunityService.cs`.

## 3. Implementation

Verified existing endpoints on `main`:
- `GET /api/v1/users/me/saved`
- `GET /api/v1/users/me/saved/{id}`
- `PUT /api/v1/users/me/saved/{id}` accepting `{ "notes": string|null, "application_status": string|null }` with FluentValidation enforcing `MaxLength(2000)` and `ApplicationTrackingStatus` (`saved`, `applied`, `interviewing`, `offered`, `rejected`, `withdrawn`).
- `DELETE /api/v1/users/me/saved/{id}`

## 4. Problems and causes

- .NET 10 SDK and SQL Server/Docker are not installed on this workstation; backend test execution and live database persistence checks could not run here.

## 5. Solutions and rejected approaches

- Retained the existing backend controller, validator, and service untouched; closed the missing UI capability in `WS07-P04` instead of adding a duplicate backend endpoint.

## 6. Reproducible validation commands

```powershell
cd backend
dotnet test MatchPoint.slnx
```

## 7. Actual evidence

- Code inspection confirmed `SavedOpportunitiesController` and `SaveOpportunityRequestValidator` support status and notes updates.
- `dotnet test MatchPoint.slnx`: `NOT_RUN` (.NET 10 SDK absent).
- Live SQL Server persistence run: `NOT_EXECUTED`.

## 8. Security

- All routes under `/api/v1/users/me/saved` require `[Authorize]` and scope queries/mutations by `User.GetRequiredUserId()`.

## 9. Limitations and handoff

- Execute `dotnet test MatchPoint.slnx` and live status/notes persistence checks against SQL Server on a machine with .NET 10 SDK and Docker.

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
