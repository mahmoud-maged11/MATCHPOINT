# WS07-P04 - Saved Opportunities Status and Notes Editing

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED_CANDIDATE |
| STATIC_VALIDATION_STATUS | PASSED_BUILD_DIFF_CHECK |
| UNIT_TEST_STATUS | PASSED_35_SHARED_SUITE |
| INTEGRATION_TEST_STATUS | PASSED_15_MOCKED_BROWSER_SHARED |
| RUNTIME_VALIDATION_STATUS | PASSED_MOCKED_BROWSER |
| LIVE_EXECUTION_STATUS | PENDING_REAL_OPPORTUNITIES |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_DATA_ACCEPTANCE |
| GIT_DELIVERY_STATUS | INTEGRATED_PENDING_COMMIT_PR |

## 11. Git delivery

- Branch: `feature/ws07-p04-saved-application-tracking`
- Commit: `9fb4929`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Saved-opportunity browser coverage passed using API fixtures, including status updates, notes validation, draft retention, reload behavior and removal.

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

Real browser saved-opportunity lifecycle, application status and notes persistence, account isolation and dashboard summary consistency using accepted opportunity IDs.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
