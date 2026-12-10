# WS07-P01 - Profile and Dashboard

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Implement the authenticated Dashboard page at `/app`, move Explore to `/app/explore`, wire Dashboard first in `AppHeader`, verify profile editing and dashboard behaviors in mocked browser tests, and ensure no hardcoded counts or placeholder statistics are displayed.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Prior local-only worktree `Graduation-Project-WS07-P01` was absent on this workstation; implemented fresh on `feature/ws07-p01-profile-dashboard` in `..\Graduation-Project-WS07-P01`.

## 3. Implementation

- `frontend/src/pages/DashboardPage.tsx`: renders six independent live blocks (`GET /api/v1/users/me`, `GET /api/v1/users/me/profile`, `GET /api/v1/users/me/saved?page=1&page_size=100`, `GET /api/v1/recommendations?page=1&page_size=3`, `GET /api/v1/insights/overview`, `GET /api/v1/data-pulse`) plus navigation cards to all sections. Each block renders its own skeleton, inline error + retry button, and honest empty states.
- `frontend/src/lib/dashboard.ts`: `computeProfileCompleteness` (13 profile fields + `skills.length` = 14 items), `summarizeSavedStatuses` (non-zero status counts only), `formatDashboardTimestamp`.
- `frontend/src/pages/RecommendationsPage.tsx`: exported `RecommendationCard` for reuse on the dashboard.
- `frontend/src/api.ts` & `frontend/src/pages/InsightsPage.tsx`: shared `InsightsOverview` interface.
- `frontend/src/main.tsx` & `frontend/src/components/AppHeader.tsx`: `/app` mapped to `DashboardPage`, `/app/explore` mapped to `OpportunitiesPage`, `Dashboard` added first in `navItems`.
- `frontend/tests/dashboard-helpers.test.ts`, `frontend/e2e/dashboard.spec.ts`, `frontend/e2e/profile.spec.ts`, `frontend/e2e/auth.spec.ts`, `frontend/playwright.config.ts`.

## 4. Problems and causes

- Initial `dashboard.spec.ts` run expected `36%` (5/14) when 6/14 profile fields were populated (`43%`) and expected `Insights query timed out.` after failing only 1 request while `AuthProvider` sets `queries: { retry: 1 }`. Adjusted test fixture to fail twice before manual retry and updated expected percentage to `43%`.

## 5. Solutions and rejected approaches

- Reused `RecommendationCard` and `AuthProvider` session-epoch query isolation instead of duplicating card markup or adding new state libraries.

## 6. Reproducible validation commands

```powershell
cd frontend
npm ci
npm run build
npm test
npm run test:e2e
```

## 7. Actual evidence

- `npm run build` (`tsc -b && vite build`): PASSED (1.23s).
- `npm test` (`vitest run tests`): 4 test files, 27 tests PASSED (`session.test.ts`: 12, `dashboard-helpers.test.ts`: 2, `auth-http.test.ts`: 9, `cache-isolation.test.ts`: 4).
- `npm run test:e2e` (`playwright test`): 10 mocked Playwright tests PASSED in 7.5s (`auth.spec.ts`: 7, `account-isolation.spec.ts`: 1, `dashboard.spec.ts`: 1, `profile.spec.ts`: 1).
- Live backend run against `/app`: `NOT_EXECUTED` (Docker and .NET 10 SDK absent on workstation).

## 8. Security

- `/app` and `/app/explore` remain inside `<ProtectedRoute>`.
- `dashboard.spec.ts` verified account transition via `storage` event clears previous identity from dashboard UI.

## 9. Limitations and handoff

- Merge `feature/ws07-p01-profile-dashboard` (`b49f825`) via PR and execute live two-account verification once backend/Docker stack is running.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_35_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_15_MOCKED_BROWSER_SHARED |
| RUNTIME_VALIDATION_STATUS | PASSED_BUILD_BROWSER |
| LIVE_EXECUTION_STATUS | PARTIAL_REAL_API_PROFILE |
| OPERATIONAL_ACCEPTANCE_STATUS | PARTIAL_PROFILE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Branch: `feature/ws07-p01-profile-dashboard`
- Commit: `b49f825`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Dashboard and profile browser tests passed using API fixtures. Preserved the contributor 14-item profile completeness model. Added empty-profile and unknown-status regression tests, dashboard-to-profile navigation, preference request assertions and skill addition/removal coverage. Corrected test mocks to match HTTP 201 skill creation and HTTP 200 deletion contracts. Live backend profile persistence passed 21/21 HTTP checks.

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

Real browser profile editing, real taxonomy and skill mutations, and all six dashboard blocks populated from the accepted serving release.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
