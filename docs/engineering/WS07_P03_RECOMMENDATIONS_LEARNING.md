# WS07-P03 - Recommendations and Learning Frontend

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Build `LearningPage.tsx` over `GET /api/v1/learning`, wire `/app/learning` and header navigation, link `"Learn: <skill>"` chips as search shortcuts to `/app/learning?q=<skill>`, and add Vitest + mocked Playwright coverage.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Branch: `feature/ws07-p03-recommendations-learning` (worktree `..\Graduation-Project-WS07-P03`).

## 3. Implementation

- `frontend/src/api.ts`: widened `Opportunity` contract fields and added `export type LearningFeed = PagedResult<Opportunity>`.
- `frontend/src/lib/learning.ts`: `buildLearningQueryString`, `formatShortDate`, and `formatLearningDeadline`.
- `frontend/src/pages/LearningPage.tsx`: search box, sort (`newest`, `relevance`, `recently_collected`), `category` / `source` / `work_mode` filters, pagination, loading skeleton, error + retry panel, honest empty state (`"No training opportunities are published right now."`), direct source enrollment link, and detail dialog backed by `GET /api/v1/learning/{id}` and `GET /api/v1/learning/{id}/sources`.
- `frontend/src/main.tsx` & `frontend/src/components/AppHeader.tsx`: `/app/learning` route inside `<ProtectedRoute>` and `Learning` entry in `navItems`.
- `frontend/src/pages/RecommendationsPage.tsx` & `OpportunitiesPage.tsx`: turned `"Learn: <skill>"` chips into `<Link to="/app/learning?q=...">` search shortcuts.
- `frontend/tests/learning-helpers.test.ts` and `frontend/e2e/learning.spec.ts`.

## 4. Problems and causes

- None during implementation; build, Vitest, and Playwright passed on the first run.

## 5. Solutions and rejected approaches

- Reused `Opportunity` and `OpportunityDetail` shapes and kept `LearningFeed` as a thin alias rather than forking DTO types or fabricating skill-to-course mappings.

## 6. Reproducible validation commands

```powershell
cd frontend
npm ci
npm run build
npm test
npm run test:e2e
```

## 7. Actual evidence

- `npm run build` (`tsc -b && vite build`): PASSED (1.55s).
- `npm test` (`vitest run tests`): 4 test files, 28 tests PASSED (including 3 tests in `learning-helpers.test.ts`).
- `npm run test:e2e` (`playwright test`): 9 mocked Playwright tests PASSED in 7.5s (including `learning.spec.ts`).
- Live `/api/v1/learning` integration: `NOT_EXECUTED` (Docker/.NET 10 SDK absent).

## 8. Security

- `/app/learning` is guarded by `<ProtectedRoute>` and verified in `auth.spec.ts`.

## 9. Limitations and handoff

- Merge `feature/ws07-p03-recommendations-learning` (`1fa0c2b`) alongside `feature/ws06-p02-recommendations-learning` (`d00c91e`) and verify against live `training` records in `WS07-P05`.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_35_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_15_MOCKED_BROWSER_SHARED |
| RUNTIME_VALIDATION_STATUS | PASSED_MOCKED_BROWSER |
| LIVE_EXECUTION_STATUS | PENDING_WAREHOUSE |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_DATA_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Branch: `feature/ws07-p03-recommendations-learning`
- Commit: `1fa0c2b`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Learning helpers and mocked browser coverage passed. Learning route, filters, detail views and recommendation learning links integrated with the backend Learning API contract.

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

Real personalized recommendations, skill gaps, learning search, training details and source enrollment links.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
