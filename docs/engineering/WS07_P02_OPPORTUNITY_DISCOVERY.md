# WS07-P02 - Opportunity Discovery Contract Gaps

Date: 2026-12-10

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
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_28 |
| INTEGRATION_TEST_STATUS | PASSED_9_MOCKED_BROWSER |
| RUNTIME_VALIDATION_STATUS | NOT_RUN |
| LIVE_EXECUTION_STATUS | NOT_EXECUTED |
| OPERATIONAL_ACCEPTANCE_STATUS | PENDING_LIVE_ACCEPTANCE |
| GIT_DELIVERY_STATUS | COMMITTED_BRANCH_PENDING_PR |

## 11. Git delivery

- Branch: `feature/ws07-p02-opportunity-discovery`
- Commit: `cf2d045`
