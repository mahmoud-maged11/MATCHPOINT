# WS07-P04 - Saved Opportunities Status and Notes Editing

Date: 2026-12-10

## 1. Goal and scope

Add application status selection and on-demand notes editing to `frontend/src/pages/SavedOpportunitiesPage.tsx` against the existing `PUT /api/v1/users/me/saved/{id}` backend endpoint.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Branch: `feature/ws07-p04-saved-application-tracking` (worktree `..\Graduation-Project-WS07-P04`).

## 3. Implementation

- `frontend/src/pages/SavedOpportunitiesPage.tsx`:
  - Replaced read-only status pill with a `<select>` of `saved`, `applied`, `interviewing`, `offered`, `rejected`, `withdrawn`.
  - Added an on-demand notes `<textarea>` with live `length/2000` counter and explicit `Save notes` button.
  - Wired `PUT users/me/saved/${opportunityId}` via `apiWrite<SavedOpportunity>` with `{ application_status, notes }`, invalidating both `['saved-opportunities']` and `['saved-status', opportunityId]` on success and showing inline confirmation.
  - On failure, displays the API `error.message` inline and preserves the user's draft in the form; disables controls while pending without optimistic updates.
  - Preserved the existing `DELETE` remove flow and invalidations.
- `frontend/e2e/saved.spec.ts` and `frontend/playwright.config.ts`.

## 4. Problems and causes

- None during implementation; build, Vitest, and Playwright passed on the first run.

## 5. Solutions and rejected approaches

- Avoided adding an HTML `maxLength={2000}` attribute that would block testing the 2001-character server validation rejection, and avoided optimistic UI updates as required.

## 6. Reproducible validation commands

```powershell
cd frontend
npm ci
npm run build
npm test
npm run test:e2e
```

## 7. Actual evidence

- `npm run build` (`tsc -b && vite build`): PASSED (1.61s).
- `npm test` (`vitest run tests`): 3 test files, 25 tests PASSED.
- `npm run test:e2e` (`playwright test`): 9 mocked Playwright tests PASSED in 7.1s (including `saved.spec.ts` verifying status change across reload, 2001-char API error + draft retention, valid notes persistence across reload, and remove flow).
- Live SQL Server persistence run: `NOT_EXECUTED`.

## 8. Security

- All writes pass the active session bearer token through `apiWrite` and React Query session-epoch boundaries.

## 9. Limitations and handoff

- Merge `feature/ws07-p04-saved-application-tracking` (`9fb4929`) via PR and verify status summary reflection on Dashboard in `WS07-P05`.

## 10. Section 21 statuses

| Status Field | Value |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_25 |
| INTEGRATION_TEST_STATUS | PASSED_9_MOCKED_BROWSER |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws07-p04-saved-application-tracking`
- Commit: `9fb4929`
