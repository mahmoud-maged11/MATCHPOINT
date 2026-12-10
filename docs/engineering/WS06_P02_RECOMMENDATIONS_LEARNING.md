# WS06-P02 - Recommendations and Learning

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Preserve existing recommendation endpoints (`RecommendationsController`, `MatchScoringEngine`) on `main` and add the missing Learning API endpoints backed exclusively by real `opportunity_type = "training"` records in the warehouse Gold layer.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Phase branch: `feature/ws06-p02-recommendations-learning` (worktree `..\Graduation-Project-WS06-P02`).

## 3. Implementation

Added in `feature/ws06-p02-recommendations-learning`:
- `backend/src/MatchPoint.Api/Controllers/LearningController.cs`:
  - `GET /api/v1/learning` (`[Authorize]`): supports `q`, `category`, `source`, `work_mode`, `page` (default 1), `page_size` (default 20, max 50), `sort` (default `newest`); builds `OpportunitySearchRequest` with `OpportunityTypes = ["training"]`, validates via `IValidator<OpportunitySearchRequest>`, and delegates to `IOpportunityRepository.SearchAsync`.
  - `GET /api/v1/learning/{id:guid}` (`[Authorize]`): calls `IOpportunityRepository.GetByIdAsync(id)` and throws `NotFoundException(..., "LEARNING_OPPORTUNITY_NOT_FOUND")` when null or `opportunity_type != "training"`.
  - `GET /api/v1/learning/{id:guid}/sources` (`[Authorize]`): verifies the record is `"training"` before returning `IOpportunityRepository.GetSourcesByOpportunityIdAsync(id)`.
- `backend/tests/MatchPoint.UnitTests/LearningControllerTests.cs` (plus `MatchPoint.Api.csproj` reference in `MatchPoint.UnitTests.csproj`): verifies forced `OpportunityTypes = ["training"]`, filter forwarding, and `LEARNING_OPPORTUNITY_NOT_FOUND` type guard.
- `backend/tests/MatchPoint.IntegrationTests/MatchPointWebApplicationFactory.cs` and `ApiEndToEndTests.cs`: adds a stub `training` opportunity, filters `SearchAsync` by `OpportunityTypes`, and asserts 401 without token, 200 with token, and 404 `LEARNING_OPPORTUNITY_NOT_FOUND` for non-training IDs.
- `backend/docs/api-contract.md`: documented all three Learning endpoints in Section 6.

## 4. Problems and causes

- Initial unit test draft referenced `NotFoundException.Code`; inspection of `backend/src/MatchPoint.Domain/Exceptions/AppException.cs` revealed the property name is `ErrorCode`, which was corrected before committing.
- .NET 10 SDK is not installed on this workstation, preventing compilation and execution of `dotnet test MatchPoint.slnx`.

## 5. Solutions and rejected approaches

- Reused `IOpportunityRepository.SearchAsync` and `OpportunitySummaryDto`/`OpportunityDetailDto` instead of writing custom SQL, introducing synthetic course records, or inventing skill-to-course mappings.

## 6. Reproducible validation commands

```powershell
cd backend
dotnet test MatchPoint.slnx
```

## 7. Actual evidence

- Code, tests, and contract documentation committed at `d00c91e` on `feature/ws06-p02-recommendations-learning`.
- `dotnet build` / `dotnet test MatchPoint.slnx`: `NOT_RUN` (.NET 10 SDK not installed on this machine).
- Live PostgreSQL training query verification: `NOT_EXECUTED`.

## 8. Security

- All `/api/v1/learning` endpoints require `[Authorize]`.
- Non-training IDs return `404 LEARNING_OPPORTUNITY_NOT_FOUND` across both `/{id}` and `/{id}/sources`.

## 9. Limitations and handoff

- Requires running `dotnet test MatchPoint.slnx` and verifying live `GET /api/v1/learning` against the warehouse on a machine with .NET 10 SDK and Docker before merging PR.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_65_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_37_SHARED_SUITE |
| RUNTIME_VALIDATION_STATUS | PASSED_SCOPED_FIXTURES |
| LIVE_EXECUTION_STATUS | PENDING_WAREHOUSE |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_DATA_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Branch: `feature/ws06-p02-recommendations-learning`
- Commit: `d00c91e`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

LearningController integrated from contributor commit d00c91e. Unit and integration suites passed, including learning authorization, training-only filtering and rejection of non-training IDs using repository fixtures.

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

Real recommendation ranking, skill-gap results, training records and learning source links against the accepted warehouse release.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
