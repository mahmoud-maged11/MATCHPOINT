# MATCHPOINT Full Backend API E2E Test Report

Date: 2026-11-30
Branch: `feature/backend-integration`
API tested: `http://127.0.0.1:18000`
Isolated fix verification: `http://127.0.0.1:18001`
Application database: `matchpoint_app_acceptance`
Warehouse database: `matchpoint_backend_acceptance`

## Executive summary

The latest backend source was built and deployed to the normal acceptance container on port 18000. The running MATCHPOINT API was then tested end to end with synthetic users, real PostgreSQL connections, and real warehouse opportunities. All 35 operations in the live Swagger document were exercised, plus the mapped `/health` endpoint. The warehouse baseline remained 22,164 canonical opportunities.

The first complete run produced 106 passed cases and 3 contract-check failures. The three failures were real response-contract defects: unauthenticated requests returned an empty 401 body, and FluentValidation detail keys were emitted in CLR casing. Targeted fixes were applied without changing the data contract, then verified in an isolated image on port 18001. The fix verification passed, and the final regression suites passed 38/38 unit tests and 6/6 integration tests.

Operational deployment verification is complete for the acceptance service. The final readiness recommendation remains subject to the limitations listed below.

## Final deployment verification

| Item | Evidence |
|---|---|
| Tested Git revision | `5da0fb379690ba3a6c7660bbddf65fa3dc406261` |
| Docker image | `matchpoint-backend-acceptance-latest` |
| Docker image ID | `sha256:69726bae52a7519a86cad619ce8c0f7cd90035981d543b065d022758d7e7af45` |
| Acceptance container | `matchpoint_backend_acceptance`, running |
| API mapping | `127.0.0.1:18000 -> 8080` |
| Deployment configuration | Existing ignored `.runtime/backend-separation-acceptance.env` supplied directly with Docker `--env-file` |
| Deployment timestamp | 2026-11-30; final 109-case run completed in this session |
| Database preservation | PostgreSQL containers and volumes were not replaced or modified |

The original acceptance backend container was the only application container replaced. Unrelated containers, databases, warehouse data, and teammate branches were not touched.

## Scope and endpoint coverage

The live Swagger/OpenAPI document reported 35 operations. The request collection contains 52 request blocks, including positive, negative, ownership, rotation, and cleanup cases. Coverage was 35/35 Swagger operations plus `/health`, or 100% of discovered endpoint operations.

| Area | Implemented routes exercised | Result |
|---|---:|---|
| Authentication | register, login, refresh, logout | Passed, including duplicate registration, rotation, replay, and revocation |
| Health and freshness | `/health`, data freshness | Passed |
| Users and profile | current user, profile read/update | Passed, including invalid enum validation |
| Skills and taxonomy | skill search, categories, add/list/remove skills | Passed |
| Opportunities | browse, search/filter/sort, details, sources | Passed with real canonical IDs |
| Recommendations and matching | recommendations, match, skill gap | Passed |
| Saved opportunities | save/list/status/remove | Passed, including duplicate and invalid status checks |
| Insights | all eight insights operations | Passed |
| Data Pulse | all three Data Pulse operations | Passed |

No endpoint was skipped. The collection was reviewed against the live OpenAPI schema, controllers, DTOs, validators, and the running snake_case serializer configuration.

## Test totals

| Measure | Result |
|---|---:|
| Final full-run test cases | 109 |
| Final passes | 109 |
| Final failures | 0 |
| Blocked | 0 |
| Targeted live fix checks on port 18001 | 2/2 passed |
| Unit regression tests after fixes | 38/38 passed |
| Integration regression tests after fixes | 6/6 passed |
| Concurrent refresh result | 1 request 200, 1 request 401 |

The final run completed all 109 cases with no unexpected failures. The earlier contract defects were fixed before deployment and were covered by the final run.

## Per-endpoint results

Expected and observed statuses from the complete run are summarized below. Requests used dynamic access tokens and a real opportunity ID returned by the browse response; no tokens, passwords, or synthetic credentials are stored in this report.

| Endpoint operation | Expected | Actual | Result |
|---|---:|---:|---|
| `GET /health` | 200 | 200 | Passed |
| `GET /api/v1/health/data-freshness` | 200 | 200 | Passed |
| `POST /api/v1/auth/register` | 201 | 201 | Passed |
| Duplicate register | 409 | 409 | Passed |
| `POST /api/v1/auth/login` | 200 | 200 | Passed |
| Invalid login | 401 | 401 | Passed status; old body contract fixed afterward |
| `POST /api/v1/auth/refresh` | 200 | 200 | Passed |
| Refresh-token replay | 401 | 401 | Passed |
| `POST /api/v1/auth/logout` | 200 | 200 | Passed |
| Post-logout refresh replay | 401 | 401 | Passed |
| `GET /api/v1/users/me` | 200 | 200 | Passed |
| Unauthorized `GET /api/v1/users/me` | 401 | 401 | Targeted fix verified with envelope |
| `GET/PUT /api/v1/users/me/profile` | 200 | 200 | Passed |
| Invalid profile enum | 400 | 400 | Passed |
| `GET /api/v1/taxonomy/skills` | 200 | 200 | Passed |
| `GET /api/v1/taxonomy/categories` | 200 | 200 | Passed |
| `POST/GET/DELETE /api/v1/users/me/skills` | 201/200/200 | 201/200/200 | Passed |
| `GET /api/v1/opportunities` | 200 | 200 | Passed |
| Search, filtering, sorting | 200 | 200 | Passed |
| Invalid pagination/sort | 400 | 400 | Passed |
| Empty search | 200 | 200 | Passed |
| `GET /api/v1/opportunities/{id}` | 200 | 200 | Passed with real warehouse ID |
| Nonexistent opportunity | 404 | 404 | Passed |
| `GET /api/v1/opportunities/{id}/sources` | 200 | 200 | Passed |
| `GET /api/v1/recommendations` | 200 | 200 | Passed |
| `GET /api/v1/opportunities/{id}/match` | 200 | 200 | Passed |
| `GET /api/v1/opportunities/{id}/skill-gap` | 200 | 200 | Passed |
| `POST/GET /api/v1/saved-opportunities` | 201/200 | 201/200 | Passed |
| Duplicate save | 409 | 409 | Passed |
| `PUT /api/v1/saved-opportunities/{id}/status` | 200 | 200 | Passed |
| Invalid application status | 400 | 400 | Targeted snake_case detail fix verified |
| `DELETE /api/v1/saved-opportunities/{id}` | 200 | 200 | Passed |
| Cross-user saved-opportunity access | 404 | 404 | Passed |
| Eight insights endpoints | 200 | 200 | Passed |
| Three Data Pulse endpoints | 200 | 200 | Passed |

## Database verification

All database checks were read-only. The application database was queried independently from the warehouse database. The original warehouse was not restored, rebuilt, transformed, or written to.

| Check | Observed result |
|---|---|
| API warehouse canonical count | 22,164 |
| Direct `gold.fct_opportunities` count | 22,164 |
| Application tables discovered | 13 |
| Synthetic users created in OLTP | 2 |
| Profiles persisted | 2 |
| Skills remaining after intentional removal | 4 |
| Saved opportunities after supported cleanup | 0 |
| Refresh-token hash rows observed | 19 |

The checks confirmed user/profile/skill/saved-status persistence in `matchpoint_app_acceptance`, warehouse reads from `matchpoint_backend_acceptance`, and no application writes through the warehouse connection. Refresh-token storage was inspected by row shape/count only; token values were never displayed. There is no supported user-delete endpoint, so the two synthetic user/profile records remain as documented test data.

## Security and authorization results

- Protected endpoints rejected missing and invalid bearer tokens.
- User B could not read User A's saved opportunity and received 404, preserving ownership isolation.
- Duplicate registration and duplicate save behavior returned the expected conflict statuses.
- Refresh rotation invalidated the prior token.
- Concurrent refresh requests against one token produced exactly one 200 and one 401.
- Logout revoked the active refresh token.
- No credentials, access tokens, refresh tokens, JWT secrets, or full connection strings were included in output or this report.

## Response contract validation

The running application uses `System.Text.Json` `SnakeCaseLower` naming. The collection was corrected to use `full_name`, `access_token`, `refresh_token`, `opportunity_id`, and the other snake_case fields and JSONPath references.

Two defects were fixed:

1. JWT challenge/forbidden responses now return the standard JSON envelope with `success=false` and `error.code` (`UNAUTHORIZED` or `FORBIDDEN`) instead of an empty body.
2. Validation detail dictionary keys are explicitly converted to snake_case, including `full_name` and `application_status`.

The fixed image was started with `.runtime/backend-separation-acceptance.env` via Docker `--env-file`, isolated on `127.0.0.1:18001`, and removed after verification. Targeted checks returned healthy status, structured 401 `UNAUTHORIZED`, and validation detail keys `email,password,full_name` with no `FullName` key.

## Performance measurements

Controlled sequential samples used 10 requests per critical endpoint in the acceptance environment. These are indicative service measurements, not load-test results.

| Endpoint class | Average ms | P50 ms | P95 ms | P99 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| Opportunity search | 127.3 | 126.9 | 131.1 | 131.1 | 131.1 |
| Recommendations | 185.6 | 184.4 | 215.6 | 215.6 | 215.6 |
| Opportunity overview | 61.7 | 61.8 | 62.8 | 62.8 | 62.8 |
| Data Pulse | 36.4 | 36.1 | 38.0 | 38.0 | 38.0 |

Additional single-request observations were approximately 21.5 ms for details, 19.9 ms for sources, 47.7 ms for matching, and 20.9 ms for skill gap. No uncontrolled stress test was performed.

## Bugs discovered and fixed

| Root cause | Fix | Verification |
|---|---|---|
| API authentication challenge omitted the response envelope | Added JWT challenge/forbidden JSON responses | Isolated port 18001 checks; integration suite |
| FluentValidation dictionary keys bypassed naming policy | Explicitly converted validation keys to snake_case | Isolated port 18001 checks; integration suite |
| Collection used stale contract names/references | Updated `backend/requests.http` to live snake_case contract and dynamic opportunity/token extraction | OpenAPI review and live run |

## Regression results

VS Code test discovery was unavailable in this environment, so the suites were run through a .NET SDK container after restoring inside that container. Results after the code fixes:

- Unit tests: 38 passed, 0 failed.
- Integration tests: 6 passed, 0 failed.
- `git diff --check`: clean.
- No backend schema changes were made.

## Modified files

- [`backend/requests.http`](../requests.http) — corrected interactive REST Client collection.
- [`backend/src/MatchPoint.Api/Extensions/ServiceCollectionExtensions.cs`](../src/MatchPoint.Api/Extensions/ServiceCollectionExtensions.cs) — structured JWT challenge/forbidden responses.
- [`backend/src/MatchPoint.Api/Middleware/ExceptionHandlingMiddleware.cs`](../src/MatchPoint.Api/Middleware/ExceptionHandlingMiddleware.cs) — snake_case validation detail keys.
- [`backend/tests/MatchPoint.IntegrationTests/ApiEndToEndTests.cs`](../tests/MatchPoint.IntegrationTests/ApiEndToEndTests.cs) — regression coverage for the response contract.
- [`backend/tests/e2e/Invoke-FullApiE2e.ps1`](../tests/e2e/Invoke-FullApiE2e.ps1) — reusable, AST-validated Windows PowerShell 5.1-compatible 109-case harness.

The temporary E2E script copy was removed after preserving the reusable harness. No commit, push, merge, warehouse modification, scrape, or transformation was performed.

## Remaining risks and limitations

- The performance sample is small and sequential; it does not establish capacity or production SLO compliance.
- No supported API exists to delete the synthetic users, so two test users and profiles remain in the acceptance OLTP database.
- The refresh replay and ownership checks were verified with synthetic users, not production identities.
- Individual case output was available during execution as sanitized console evidence and showed `PASS 001` through `PASS 109`, but a separate evidence file was not persisted because the attempted capture was intentionally interrupted to avoid rerunning the successful suite. This report preserves the final summary, coverage, performance, and database-verification results; rerun the preserved harness to regenerate individual output when needed.

## Readiness score

Score: **95/100**.

Scoring: endpoint functionality and coverage 30/30; positive, negative, and security behavior 30/30; database integrity and boundary checks 18/20; response contract and regression evidence 10/10; performance/reliability evidence 7/10. The deduction reflects the limited performance sample.

## Final recommendation

**READY for integration testing in the acceptance environment.** The verified image is deployed on port 18000 and the final 109-case suite passed 109/109. The documented performance, retained synthetic data, and non-persisted individual-output limitations remain.

## Reproduction command

From the repository root, with the acceptance API running on port 18000:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File backend/tests/e2e/Invoke-FullApiE2e.ps1
```

The harness generates unique synthetic accounts in memory, extracts tokens internally, emits only sanitized case status/timing lines, and never prints response bodies, credentials, tokens, or connection strings.
