# WS07-P02 - Opportunity Discovery Contract Gaps

Date: 2026-12-10

> **Historical context:** Sections 1-9 and 11 preserve the original contributor-phase record. Earlier toolchain blockers, test counts and delivery instructions describe that historical environment. Section 10 and the integrated acceptance update below provide the current candidate status.

## 1. Goal and scope

Close the three frontend contract gaps in `frontend/src/api.ts` and `frontend/src/pages/OpportunitiesPage.tsx`: deadline precision/raw/reliability, salary period, and raw applicant eligibility.

## 2. Provenance

- Baseline commit: `0c793192283588ba92ce7290619f1b206d14dd8f` (`main`).
- Branch: `feature/ws07-p02-opportunity-discovery` (worktree `..\Graduation-Project-WS07-P02`).

## 3. Implementation

- `frontend/src/api.ts`: widened `Opportunity` with `applicant_eligibility_raw: string | null` and full `dates` fields (`published_at_raw`, `published_at_precision`, `deadline_raw`, `deadline_precision`, `is_deadline_reliable`).
- `frontend/src/lib/opportunityContract.ts`: added `formatOpportunityDate`, `formatSalaryWithPeriod` (appending period when present and not `'unknown'`), `formatDeadlineDisplay` (precision, differing `deadline_raw`, and `"Source deadline may be unreliable"` warning), and `formatEligibilityDisplay` (verbatim or `"Not specified by the source"`).
- `frontend/src/pages/OpportunitiesPage.tsx`: updated `OpportunityCard` to render a deadline chip only when `deadline` is present and `is_deadline_reliable` is true; updated `DetailContent` to show salary period, deadline precision/raw/reliability warning, and the `Eligibility` card.
- `frontend/tests/opportunity-contract.test.ts` and `frontend/e2e/opportunities.spec.ts`.

## 4. Problems and causes

- `Intl.DateTimeFormat('en', ...)` formats as `Dec 24, 2026` on Windows Node/Chrome rather than `24 Dec 2026`; test assertions were aligned to the actual `Intl` output.

## 5. Solutions and rejected approaches

- Mapped known warehouse `salary_period` values (`monthly`, `yearly`, etc.) to human-readable suffixes while refusing to display `"per unknown"` or invent missing periods.

## 6. Reproducible validation commands

```powershell
cd frontend
npm ci
npm run build
npm test
npm run test:e2e
```

## 7. Actual evidence

- `npm run build` (`tsc -b && vite build`): PASSED (1.36s).
- `npm test` (`vitest run tests`): 4 test files, 28 tests PASSED (including 3 tests in `opportunity-contract.test.ts`).
- `npm run test:e2e` (`playwright test`): 9 mocked Playwright tests PASSED in 6.2s (including `opportunities.spec.ts`).
- Live warehouse record rendering check: `NOT_EXECUTED`.

## 8. Security

- Renders `applicant_eligibility_raw` as plain text inside React JSX (no `dangerouslySetInnerHTML`).

## 9. Limitations and handoff

- Merge `feature/ws07-p02-opportunity-discovery` (`cf2d045`) via PR and verify against live Gold records during `WS07-P05`.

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

- Branch: `feature/ws07-p02-opportunity-discovery`
- Commit: `cf2d045`

## 12. Integrated acceptance update

Date: 2026-12-10

### Integration provenance

- Integration branch: integration/ws06-ws07-final.
- Integration baseline: 9541875ad75ccbbfa4c3238e4cc38c927c1bd00b.
- Contributor revision: 9456c6a1fde207105833f12e63ae6064afdb1251.
- Implementation scope: seven backend files and twenty-four frontend files.
- Existing P00 acceptance and security changes preserved.

### Current phase evidence

Opportunity contract helpers and browser tests passed. Deadline reliability, salary period and eligibility rendering retained. Added backward-compatible redirect from /app/opportunities to /app/explore and verified it in Chromium.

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

Real opportunity discovery, filters, pagination, details, source links and date rendering against accepted Gold records.

The warehouse-dependent acceptance remains pending until the Airflow serving handoff. The current isolated runtime deliberately excludes warehouse and ClickHouse connectivity.

### Current delivery status

Candidate integration and validation completed within the recorded scope. Commit, push, pull request, merge and post-merge verification remain pending. Full operational acceptance is not claimed.
