# WS07-P03 - Recommendations and Learning Frontend

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_28 |
| INTEGRATION_TEST_STATUS | PASSED_9_MOCKED_BROWSER |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws07-p03-recommendations-learning`
- Commit: `1fa0c2b`
