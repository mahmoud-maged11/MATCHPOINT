# WS07-P01 - Profile and Dashboard

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_27 |
| INTEGRATION_TEST_STATUS | PASSED_10_MOCKED_BROWSER |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws07-p01-profile-dashboard`
- Commit: `b49f825`
