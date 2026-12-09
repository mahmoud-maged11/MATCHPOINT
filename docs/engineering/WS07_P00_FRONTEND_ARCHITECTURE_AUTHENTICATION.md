# WS07-P00 - Frontend Architecture and Authentication

Date: 2026-12-09.

## 1. Goal and scope

Establish the frontend architecture, authentication lifecycle,
protected navigation, session isolation, dependency security,
and reproducible browser acceptance for MATCHPOINT.
Later frontend feature phases and production deployment are excluded.

## 2. Initial state and provenance

- Working branch: feature/ws07-p00-frontend-auth.
- Starting baseline: 624f21e7421beec2e9be3be7af7b994990876a53.
- Latest reviewed main: e24a3ad825b0763b03de2f8d073faec7ee8f31c1.
- Existing frontend implementation was retained and hardened.
- Historical implementation was adapted to the current workstream contracts.
- No overlapping upstream frontend changes were identified.
- Backend authentication acceptance was established through PR #41.

## 3. Implementation and rationale

- Restore the missing shared class-name utility and correct its ignore rule.
- Centralize session validation, generation tracking and token rotation.
- Deduplicate concurrent refresh requests within the active session.
- Reject stale responses belonging to a previous session generation.
- Isolate React Query clients and caches across account transitions.
- Preserve remembered and session-only authentication behavior.
- Clear local authentication state immediately on logout.
- Replace misleading live-match preview and security marketing claims.
- Separate mocked browser tests from explicitly authorized live tests.
- Exclude generated security-validation build artifacts from Git.

## 4. Architecture and data flow

React UI -> authentication context -> session boundary -> API client
-> ASP.NET Core API -> isolated SQL Server application database.

The backend owns authentication and persistent application identity.
Frontend session generation and query-cache boundaries prevent reuse
of previous-account state within the tested scenarios.
The frontend does not connect directly to application or warehouse databases.

## 5. Technologies and verified versions

- Node.js 26.14.0.
- npm 11.21.3.
- React 18.3.1.
- TypeScript 5.6.3.
- React Router DOM 7.18.7.
- Zod 4.6.7.
- Vite 8.4.2.
- Vitest 5.1.2.
- React Hook Form resolvers 7.0.12.
- Vite React plugin 6.3.1.
- Playwright 1.65.2 with installed Chrome.
- Backend: ASP.NET Core net10.0.

The six upgraded dependency versions were independently verified
against the manifest, lockfile and installed packages.

## 6. Problems and confirmed causes

- Missing shared utility: broad repository ignore rule excluded its directory.
- Session isolation: shared cache and asynchronous authentication transitions
  required explicit account-generation boundaries.
- Dependency security: initial audit identified nine findings, including
  two critical and three high-severity findings.
- Test isolation: the default browser configuration lacked explicit
  test selection, and live authentication lacked an isolation guard.
- Generated validation artifacts were not initially excluded from Git.

## 7. Solutions and rejected approaches

Existing application architecture was preserved rather than rewritten.
Dependency upgrades were selected using strict peer and engine compatibility.
A blanket dependency replacement was not required.
HTML string comparison alone was insufficient for artifact verification;
served JavaScript and CSS assets were instead verified by SHA-256.
The exact cause of the earlier HTML comparison failure was not established.

## 8. Reproducible validation commands

Run from frontend after installing the locked dependencies:

    npm ci
    npm audit --json
    npm audit --omit=dev --json
    npm run build
    npm test
    npm run test:e2e

For live acceptance, provision an isolated backend and application
database, verify their identities and health, build with the matching
VITE_API_BASE_URL, and serve the verified artifact on port 4179.
Set MP_LIVE_ISOLATION_VERIFIED=1 only after completing these checks.

    npm run test:e2e:live
    npm run test:e2e:security

The environment flag is an explicit operator attestation, not an
independent proof of database isolation.

## 9. Actual post-upgrade acceptance evidence

| Check | Result |
|---|---|
| Dependency version parity | 6/6 matched |
| Full dependency audit | Zero reported vulnerabilities |
| Production dependency audit | Zero reported vulnerabilities |
| TypeScript validation | Passed |
| Production build | Passed |
| Unit tests | 25/25 passed |
| Mocked browser tests | 8/8 passed |
| Real authentication browser journey | 1/1 passed |
| Real session security browser tests | 2/2 passed |
| Served JS/CSS artifact hashes | 5/5 matched |
| Isolated backend health | HTTP 200 |

Total post-upgrade acceptance: 36/36 tests passed.

## 10. Live behavior and security evidence

Actual isolated backend requests verified registration, login,
remembered-session reload, session-only reload, logout, protected
navigation and independent account identity.

A deliberately invalid access token triggered a real HTTP 401,
one successful refresh, token rotation and authorized retry.
A real account transition without document reload verified that
the previous account profile was not retained in the tested UI state.

No mocked responses were used for the three live browser tests.
No production database writes or Airflow modifications were performed.
Live tests created synthetic accounts in the isolated application database.

## 11. Final test safety hardening

After the 36-test acceptance, four configuration/test-support files
were updated without modifying application source code.

- Default browser discovery: 8 mocked tests.
- Live authentication discovery: 1 test.
- Live security discovery: 2 tests.
- Unauthorized live authentication: exit 1 at the isolation guard.
- Generated artifact ignore verification: passed.
- Git diff validation: passed.

Discovery is not counted as execution. The unauthorized execution
is a separate negative safety check. The successful 36-test evidence
predates these final test-support changes; it was not repeated.

## 12. Section 21 acceptance statuses

| Status | Result |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_25 |
| INTEGRATION_TEST_STATUS | PASSED_8_MOCKED_BROWSER |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED_ARTIFACT_VERIFIED |
| LIVE_EXECUTION_STATUS | PASSED_3_REAL_BROWSER |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED_ISOLATED |
| GIT_DELIVERY_STATUS | MERGED_VERIFIED_PR43 |

## 13. Limitations and handoff

Production deployment, full-system integration, comprehensive
cross-page account isolation and later frontend feature acceptance
remain separate gates. The dependency audit is point-in-time evidence,
not a guarantee of absence of all security defects.

Next phase: WS07-P01 - Profile and Dashboard.

## 14. Git delivery

Implementation delivery completed through PR #43.

## 15. Verified delivery closure

- Accepted implementation commit: 4f37ec49aa39464a64c885b593ce993e9101238a.
- Delivery head: 79ee8edae990053a20783d4c465f5df4a04c86c3.
- Pull request: #43, merged and closed.
- Merge commit: ea2b9d546838aa3d9ac1bd8c5df8827fc197213f.
- PR scope: 23 files.
- Three documentation conflicts resolved without changing accepted frontend code.
- Upstream documentation preserved.
- Remote delivery and main ancestry verified.
- Operational acceptance remains scoped to the isolated environment.
- Production deployment remains a separate acceptance gate.
