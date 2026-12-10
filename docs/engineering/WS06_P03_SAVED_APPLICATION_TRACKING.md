# WS06-P03 - Saved Opportunities and Application Tracking

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_65_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_37_SHARED_SUITE |
| RUNTIME_VALIDATION_STATUS | PASSED_SQLSERVER_FIXTURES |
| LIVE_EXECUTION_STATUS | PENDING_REAL_OPPORTUNITIES |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_DATA_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Code already delivered on `main` (`0c79319`).
- Documentation added on `feature/ws07-p05-analytics-acceptance`.

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Existing saved-opportunity implementation preserved. Integrated SQL Server API journey passed with warehouse repository fixtures, including saved-opportunity and account-isolation behavior.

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

Saved opportunity lifecycle, application status and notes persistence using real eligible opportunity IDs from the accepted Gold release.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
