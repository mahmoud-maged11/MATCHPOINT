# WS06-P02 - Recommendations and Learning

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | NOT_RUN |
| UNIT_TEST_STATUS | NOT_RUN |
| INTEGRATION_TEST_STATUS | NOT_RUN |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws06-p02-recommendations-learning`
- Commit: `d00c91e`
