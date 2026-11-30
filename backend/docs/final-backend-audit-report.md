# MATCHPOINT Final Backend Audit

## 1. Executive summary

The isolated backend is operational and suitable for review of the current MVP backend scope. It is an ASP.NET Core 10 API using PostgreSQL 16 for both application data (`app` schema) and read-only warehouse access through Silver/Gold. The acceptance environment preserved the original `matchpoint` warehouse and used dedicated acceptance roles.

The audit found and fixed one production-visible PostgreSQL query defect in work-mode/employment insights and one test-infrastructure defect that prevented .NET tests from actually running. The API acceptance suite passed 42/42 checks after the query fix. The .NET test projects now execute as test projects and provide evidence: 42 passed, 0 failed, 0 skipped.

## 2. Feature inventory

| Area | Assessment |
|---|---|
| Registration, login, logout, refresh | Implemented; Identity password hashing, lockout, refresh rotation and revocation exercised |
| Profiles, preferences, skills | Implemented with ownership-bound `/users/me` routes and validation |
| Discovery/search/filter/sort/pagination | Implemented against Gold with parameterized SQL, deterministic opportunity ordering and bounded pages |
| Details and source attribution | Implemented, including original source URLs and source records |
| Recommendations | Implemented with profile-derived candidates, rule-based scoring, explainability and fallback for incomplete profiles |
| Match and skill gap | Implemented with explicit factors, missing skills and unknown-data explanations |
| Saved opportunities | Implemented with user ownership, idempotent save behavior and application status validation |
| Taxonomy | Implemented for skills and categories |
| Insights | Implemented for overview, skills, organizations, categories, locations, trends, work modes and sources |
| Data Pulse/freshness | Implemented and exercised against the acceptance warehouse |
| Health | Application and warehouse health checks plus Gold freshness endpoint implemented |

## 3. Findings and fixes

### P1 — Fixed: work-mode insight query used nonexistent Gold columns

The repository selected `is_unreported_bucket`, `canonical_opportunity_count`, and `active_opportunity_count`, but PostgreSQL Gold exposes `work_mode`/`employment_type`, `opportunities_with_*_count`, and `active_opportunities_count`. The result was HTTP 500 / SQLSTATE 42703.

Fix: map the actual Gold columns and derive `IsUnreportedBucket` from the `unreported` value. Verification: the endpoint returned HTTP 200 and the complete API runner passed 42/42.

### P1 — Fixed: .NET test projects were not marked as test projects

`dotnet test` previously built with exit code 0 without discovering tests because `IsTestProject` was absent. Both test projects now declare it. Verification: Unit 37 passed, Integration 5 passed, failed 0, skipped 0.

### P2 — Documented: recommendation candidate cap

Recommendations score a bounded candidate set of 300 warehouse rows before ordering. This is practical for the MVP but means `total` is the scored candidate total, not necessarily the full warehouse population. It avoids introducing a new infrastructure dependency; a future optimization can push more scoring into SQL or use a precomputed feature layer.

### P2 — Documented: historical documentation vocabulary

FastAPI and SQL Server references remain in historical handoff/planning records for traceability. Current backend documentation marks them superseded and identifies ASP.NET Core/PostgreSQL as the implementation. The approved Data Contract and warehouse schemas were not changed.

## 4. Security review

- JWT validation checks issuer, audience, lifetime, signing key, and a one-minute clock skew.
- Refresh tokens are cryptographically random, rotated on refresh, revoked on logout, and reuse of a revoked token revokes active tokens for that user.
- ASP.NET Identity hashes passwords and enforces password complexity plus five-attempt lockout.
- Protected resources derive the user ID from the authenticated claims; saved/profile/skill queries are scoped by that ID.
- SQL is parameterized through Dapper/EF; dynamic SQL fragments are selected from validated enums/allow-lists.
- Authentication endpoints have a fixed-window rate limit.
- Credentials are supplied from ignored local environment files; no credentials or tokens are included in the audit report or staged files.
- Application and warehouse acceptance roles are separate. The warehouse role is read-only; the application role is limited to `app` in the acceptance database.
- Error middleware returns generic 500 messages outside Development and does not expose database details to production clients.

The final credential-like finding review covered 93 staged findings across source, scripts, configuration, and documentation. The 8 findings initially requiring manual resolution were independently checked without printing their values: `.env.example` lines 33–36 are non-secret issuer/audience and expiry configuration; `appsettings.Development.json` lines 2 and 6 are configuration-section keys with no credential value; and `docker-compose.yml` lines 65–66 contain environment-variable references rather than embedded credentials. Final classification: 0 real secrets and 0 unresolved findings; the remaining findings are safe placeholders, safe environment references, documentation references, runtime-secret handling, or false positives. This is screening evidence, not a substitute for deployment secret rotation and access control.

Remaining security limitations: refresh tokens are stored as bearer values in the application database rather than as one-way hashes; production secret rotation, HTTPS termination, persistent ASP.NET Data Protection keys, and a production CORS allow-list require deployment policy. The integration test host also reports ephemeral Data Protection keys, which is expected for the isolated test container. These are not changed because they require a deployment/security rollout beyond the isolated acceptance scope.

## 5. Architecture and maintainability

The layering is clear: controllers handle transport, Application owns DTOs/validation/scoring/interfaces, Domain owns entities/enums, and Infrastructure owns EF/Dapper/authentication/services. Cancellation tokens are propagated through controllers and repository calls. Warehouse reads use a short command timeout and lock-retry helper. The new PostgreSQL migration uses `app` as the default schema and does not alter the warehouse schema.

The integration test host intentionally replaces warehouse repositories with deterministic stubs; the API acceptance runner is the evidence for real PostgreSQL warehouse behavior. Generated `bin`, `obj`, publish output, caches, `.env`, and `.runtime` artifacts are excluded from the staged change.

## 6. Performance and reliability

The acceptance runner completed 42 endpoint checks against the local container and real warehouse. Queries use bounded pages, `EXISTS` for bridge filters to avoid row multiplication, parameterized SQL, connection pooling, and five-second Dapper command timeouts. No production performance claim is made from this local run. No Redis, broker, or other infrastructure was added.

Observed reliability boundary: recommendation scoring is in-process over at most 300 candidates, and insights execute multiple result sets where appropriate. Empty results are represented as successful empty pages/lists. Further load testing and query-plan review belong to deployment readiness.

## 7. Frontend integration readiness

The API has stable `/api/v1` routes, snake_case JSON, a common `{ success, data, error, meta }` response shape, JWT bearer authentication, validation errors, nullable-data handling, Swagger in Development, and an endpoint inventory. The frontend still needs to be integrated and tested by its owner. Application tracking currently exists as status on saved opportunities; a separate application-history workflow is not claimed.

## 8. Improvements considered but rejected

- Redis/caching: rejected because no demonstrated bottleneck exists in the isolated environment.
- ML recommendations: rejected because the current contract and warehouse data support transparent rule-based matching, not a validated training/evaluation dataset.
- Warehouse schema changes: rejected to preserve the approved Data Contract and teammate-owned dbt models.
- Taking over Airflow, ClickHouse, Power BI, or React: rejected because those remain separate team responsibilities.
- Broad SQL Server compatibility: rejected because the actual MATCHPOINT backend uses PostgreSQL 16.

## 9. Test evidence

| Test group | Passed | Failed | Skipped | Evidence |
|---|---:|---:|---:|---|
| MatchPoint.UnitTests | 37 | 0 | 0 | Docker SDK 10.0, xUnit/TRX output |
| MatchPoint.IntegrationTests | 5 | 0 | 0 | Docker SDK 10.0, xUnit/TRX output |
| API acceptance | 42 | 0 | 0 | `Invoke-ApiAcceptance.ps1`, real isolated PostgreSQL Gold |
| Total executed test cases | 84 | 0 | 0 | Sum of the three groups |

The API acceptance report records health, authentication, authorization denial, user operations, taxonomy, opportunity routes, recommendations, match/skill-gap, saved lifecycle, insights, data pulse, token rotation/revocation, and a Gold-row assertion. No acceptance setup was repeated after successful completion.

## 10. Remaining risks and limitations

- Airflow scheduling, ClickHouse loading, Power BI, React, persistent ingestion automation, production source authorization, deployment, and whole-platform E2E remain pending.
- Local acceptance is not a production load/security certification.
- Refresh-token-at-rest hashing and production key rotation remain deployment hardening items.
- A future recommendation design may need a larger candidate strategy and offline relevance evaluation.

## 11. MVP completeness and score

| Dimension | Score |
|---|---:|
| Functional completeness | 17/20 |
| Warehouse integration and data correctness | 18/20 |
| Architecture and maintainability | 13/15 |
| Security | 12/15 |
| Recommendations and business logic | 8/10 |
| Testing and reliability | 10/10 |
| Performance | 4/5 |
| Documentation | 5/5 |
| **Total** | **87/100** |

The score is for the implemented backend MVP scope, not the unfinished whole platform. The deductions reflect pending frontend/downstream integration, plaintext refresh-token storage, local-only performance evidence, and the bounded recommendation candidate set.

## 12. Push-readiness verdict

**Conditionally ready for human review, not authorized for push or merge.** The isolated worktree has no requested push or merge operation. Original PostgreSQL data, other containers, volumes, the approved Data Contract, and unrelated team components were preserved.
