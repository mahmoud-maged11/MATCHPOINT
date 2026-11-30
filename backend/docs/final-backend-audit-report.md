# MATCHPOINT Final Backend Audit and Improvement Sprint Report

**Scope:** isolated backend integration worktree and acceptance database only. The original `matchpoint` warehouse, approved Data Contract, existing database roles, Docker volumes, and unrelated containers were preserved.

## 1. Executive summary

The ASP.NET Core 10 backend is operational against PostgreSQL 16 with independent OLTP and OLAP databases. The isolated acceptance pair is `matchpoint_app_acceptance` for application state and the existing `matchpoint_backend_acceptance` for warehouse reads. The prior sprint implemented secure refresh-token hashing; this separation sprint preserved it and verified runtime/migration role isolation.

Final evidence: build succeeded with 0 warnings/errors; .NET tests passed 43/43; API acceptance passed 44/44; health endpoints returned 200/200; recommendation benchmark showed 100% top-20 recall and positional agreement at cap 1000 for all three representative synthetic profiles; and the API benchmark completed with 0 errors for 1,000 measured requests.

## 2. Complete feature inventory

| Capability | Status | Evidence / limitation |
|---|---|---|
| Registration, login, logout, refresh | Implemented and tested | Identity password hashing, expiry, rotation, revocation, replay detection; concurrent refresh regression passed in the separate OLTP database |
| User profile, preferences, skills | Implemented and tested | Ownership-bound `/users/me` routes and validation |
| Opportunity discovery | Implemented and tested | Gold-backed, deterministic ordering, bounded pages |
| Search and filtering | Implemented and tested | Parameterized SQL, full-text/ILIKE fallback, window-count optimization; search remains the slowest measured route |
| Opportunity details and source attribution | Implemented and tested | Canonical opportunity identity and source URLs/records |
| Recommendations | Implemented and tested | Profile-derived rule scoring, explainability, skill gaps, unknown-data handling; cap is now 1000 |
| Matching and skill-gap analysis | Implemented and tested | Explicit factors and missing/unknown explanations |
| Saved opportunities | Implemented and tested | User ownership, idempotent save behavior, status validation |
| Taxonomy and reference data | Implemented and tested | Skills and categories |
| Market insights | Implemented and tested | Overview, skills, organizations, categories, locations, trends, work modes, sources |
| Data Pulse and freshness | Implemented and tested | Real acceptance warehouse Gold freshness endpoint |
| Health checks | Implemented and tested | `/health` and `/health/data-freshness` returned 200 |
| Scheduled Airflow orchestration | Pending | Data collection and warehouse ingestion are completed; scheduling remains another team responsibility |
| Frontend, ClickHouse, Power BI, production deployment | Pending integration | Not claimed as backend-complete |

## 3. Missing or incomplete MVP functionality

No P0 or P1 blocker remained within the backend MVP scope after this sprint. Remaining items are frontend browser E2E integration; scheduled Airflow orchestration and downstream ClickHouse/Power BI publication; a separate application-history workflow; and production HTTPS, persistent encrypted ASP.NET Data Protection keys, secret rotation policy, and deployment observability. Recommendation relevance is measured against the implemented scoring baseline and representative synthetic profiles, not human-labeled production outcomes.

## 4. Discoveries, root causes, and improvements implemented in this sprint

### P1 — Refresh tokens were persisted as plaintext

New tokens are cryptographically random and only their lower-case SHA-256 digest is persisted. SHA-256 is appropriate because the token has high entropy and is not user-memorable; a slow password KDF is required for passwords, not opaque random bearer tokens. HMAC-SHA-256 was rejected because pepper lifecycle adds complexity without materially improving protection for these tokens.

Rotation stores `ReplacedByTokenHash`, clears legacy plaintext fields, and marks the prior token revoked. Relational refresh uses `SELECT ... FOR UPDATE` inside the Npgsql execution strategy, so concurrent requests cannot both rotate the same token. Reuse of a revoked token revokes active sessions. Logout and legacy lookup support migration compatibility.

Nullable legacy columns remain for one compatibility release. The startup migration service hashes legacy `Token` and `ReplacedByToken`, clears plaintext fields, and is idempotent. A later cleanup migration may drop those columns after verifying no legacy rows remain. A unique index covers `TokenHash`; the Data Contract and warehouse schema are unchanged.

Verification: migrations applied only to `app` in `matchpoint_app_acceptance`; application-role migration history and columns verified; warehouse role could read Gold but could not update it. Unit hashing regression passed; concurrent refresh observed exactly one success and one unauthorized response; all 44 acceptance checks passed.

### P1 — Recommendation cap could exclude relevant opportunities

The old 300-candidate retrieval cap was applied before scoring. Exhaustive scoring over 12,868 active candidates showed cap 300 top-20 recall of 75% for a skills profile and 15% for a mixed profile; category recall was 100%. The cap was raised to 1000 after measurement, preserving deterministic ordering, explainability, unknown-data behavior, and the public response shape.

At cap 1000, all three representative profiles achieved 100% top-20 recall and 100% positional agreement with exhaustive scoring. Measured p50 scoring latency was 98.63–144.50ms versus 676.17–715.13ms exhaustive. This is an evidence-based compromise, not a production guarantee. `total` and pagination represent the scored recommendation candidate set, not the entire warehouse population.

### P1 — Search executed an expensive predicate twice

Search previously ran a full-text/ILIKE predicate once for `COUNT(*)` and again for page data. The page query now uses `COUNT(*) OVER()` and falls back to a count query only for an out-of-range page. At concurrency 1, search p50 improved from 1909.98ms to 918.21ms and p95 from 7101.31ms to 950.51ms. At concurrency 4, p50 improved from 2562.28ms to 1282.06ms and p95 from 3557.20ms to 1780.27ms. Both runs had 0 errors.

## 5. Functional and business-logic review

Recommendations are personalized from skills, categories, interests, experience, location, and work mode. Match explanations identify applied and unknown factors; missing attributes are not silently treated as negative matches. Candidate ordering is deterministic. Search filters use `EXISTS` for bridge tables to avoid duplicate opportunities. Active-status defaults, explicit statuses, null arrays, empty datasets, and deterministic date/opportunity ordering were inspected and exercised. A labeled relevance set is still needed before changing scoring weights; no unsupported ML or fabricated relevance data was introduced.

## 6. Architecture and code-quality review

Controllers remain transport-focused; Application owns contracts, validation, interfaces, and scoring; Domain owns entities; Infrastructure owns EF Core, Dapper, authentication, and services. Cancellation tokens are propagated, warehouse commands have bounded timeouts, and application writes use EF Core transactions. Refresh transactions are compatible with Npgsql retry execution strategies. No N+1 pattern was introduced. Benchmark projects are standalone tooling, not production dependencies. Generated `bin`, `obj`, publish output, caches, `.runtime`, and local environment files are ignored and not staged.

## 7. PostgreSQL and warehouse integration review

Changed warehouse SQL remains read-only and parameterized, targeting existing Silver/Gold objects and canonical `opportunity_id` values. The search optimization changes execution shape only; it does not modify tables, views, dbt models, source data, or the approved Data Contract. The acceptance migration touched only application tables in `app` inside `matchpoint_app_acceptance`; no application table exists in the warehouse acceptance database. Separate runtime, migration, and warehouse login roles were used for verification.

## 8. Security review

JWT issuer, audience, lifetime, signing key, and clock-skew validation remain enabled. Passwords use ASP.NET Identity hashing and lockout. New refresh tokens are not persisted plaintext; rotation, revocation, replay detection, and expiration remain supported. Resource ownership is claim-scoped. Dapper and EF parameters prevent SQL injection; dynamic clauses use validated selections. Authentication endpoints are rate-limited and non-development errors are sanitized. Acceptance credentials are in an ignored local environment file and were not printed or committed.

Remaining deployment risks are persistent Data Protection key storage, HTTPS enforcement, production secret rotation, and external vulnerability scanning. The isolated container's ephemeral Data Protection warning is expected and is not production certification.

## 9. Performance and reliability findings

Methodology: 5 warm-up requests per endpoint, then 25 rounds at concurrency 1 and 4 (25 and 100 measured requests per endpoint), local Docker API and PostgreSQL acceptance database. Across 8 endpoints and both levels: 1,000 measured requests, 0 errors.

| Endpoint | c=1 p50/p95/p99 ms | c=4 p50/p95/p99 ms |
|---|---:|---:|
| Discovery | 68.42 / 78.81 / 78.92 | 67.37 / 93.41 / 96.11 |
| Search-filter | 918.21 / 950.51 / 966.48 | 1282.06 / 1780.27 / 1878.23 |
| Details | 4.73 / 5.35 / 6.42 | 4.89 / 5.87 / 6.01 |
| Recommendations | 76.43 / 100.73 / 102.30 | 103.05 / 116.78 / 122.56 |
| Match | 7.48 / 7.98 / 8.67 | 7.69 / 8.76 / 13.99 |
| Skill-gap | 7.36 / 8.33 / 8.87 | 7.45 / 8.01 / 10.44 |
| Insights | 42.67 / 48.24 / 48.53 | 43.37 / 44.37 / 45.94 |
| Data Pulse | 18.84 / 21.08 / 23.39 | 18.54 / 19.08 / 19.51 |

Before the change, PostgreSQL `EXPLAIN ANALYZE` showed roughly 935ms for the active full-text count alone, with parallel bitmap heap work and approximately 34k buffer hits. The single-query change removes duplicate count work without changing warehouse structures. Connection pooling, short command timeouts, bounded pages, and graceful empty results remain in place. These are local measurements, not production load claims.

## 10. Frontend integration readiness

The API uses stable `/api/v1` routes, snake_case JSON, `{ success, data, error, meta }`, explicit nulls, JWT bearer authentication, validation errors, documented pagination, and nullable array semantics. Refresh-token storage and database separation are internal; the public request/response contract is unchanged. Swagger is available in Development and the endpoint inventory lists implemented routes. Remaining limitations are no completed browser E2E run, pending frontend ownership, and documented recommendation-total semantics.

## 11. Tests and regression evidence

| Test group | Passed | Failed | Skipped | Evidence |
|---|---:|---:|---:|---|
| MatchPoint.UnitTests | 38 | 0 | 0 | Docker SDK 10.0 / xUnit |
| MatchPoint.IntegrationTests | 5 | 0 | 0 | Docker SDK 10.0 / xUnit; in-memory/stub integration |
| API acceptance | 44 | 0 | 0 | PowerShell runner against real isolated PostgreSQL Gold |
| **Total executed cases** | **87** | **0** | **0** | Sum of all three groups |

The new unit test covers deterministic non-plaintext hashing. Acceptance covers concurrent refresh rotation, replay/revocation, ownership denial, invalid inputs, recommendation/match/skill-gap paths, analytics, freshness, and a Gold-row assertion. Benchmark tools are controlled measurements, not counted as xUnit cases.

## 12. Improvements considered but rejected

- **HMAC-SHA-256:** rejected for high-entropy opaque tokens because key lifecycle adds complexity without meaningful benefit; revisit if token generation changes.
- **Immediate legacy-column removal:** rejected during compatibility migration; nullable columns remain while the idempotent migrator clears values.
- **Unbounded/exhaustive recommendations:** rejected because exhaustive scoring was 4–7x slower; cap 1000 achieved full measured top-20 agreement.
- **Warehouse schema/index changes:** rejected to preserve the Data Contract and teammate-owned dbt models.
- **Redis, broker, vector database, or ML:** rejected because no measured requirement or validated labeled dataset supports the added scope.
- **Taking over Airflow, ClickHouse, Power BI, or frontend work:** rejected as teammate responsibilities.

## 13. Evidence-based quality score

| Dimension | Score | Rationale |
|---|---:|---|
| Functional completeness | 18/20 | Backend MVP routes accepted; frontend/downstream integration pending |
| Warehouse integration and data correctness | 19/20 | Real PostgreSQL evidence and contract-preserving read-only queries |
| Architecture and maintainability | 14/15 | Clear layers, cancellation, transactions, timeouts, targeted changes |
| Security | 14/15 | Hashed refresh tokens, rotation/replay controls, ownership and least privilege; deployment hardening remains |
| Recommendations and business logic | 9/10 | Explainable deterministic scoring and 100% measured top-20 agreement at cap 1000; no labeled production set |
| Testing and reliability | 10/10 | 87/87 cases passed plus benchmark evidence |
| Performance | 4/5 | Search materially improved but remains the local bottleneck; not production evidence |
| Documentation | 5/5 | Audit, contract, setup, acceptance, reconciliation log, and project DOCX synchronized |
| **Total** | **93/100** | Evidence-based local backend assessment, not production certification |

## 14. Final verification and push-readiness

Build: passed, 0 warnings, 0 errors. Health: `/health` 200 and `/health/data-freshness` 200. API acceptance: 44/44. .NET tests: 43/43. Database isolation regression: passed; application runtime and migration roles were denied warehouse access, warehouse role was denied application access, and both were denied data access to original `matchpoint`. Data Contract: unchanged. Original warehouse, existing roles, other containers, and volumes: preserved. The final staged-file and secret review is performed immediately before the local commit and reports metadata only, never secret values.

**Verdict: ready for human review and a local commit; no push or merge is authorized.**
