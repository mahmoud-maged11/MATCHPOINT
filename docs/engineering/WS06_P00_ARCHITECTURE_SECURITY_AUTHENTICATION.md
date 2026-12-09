# WS06-P00 Architecture, Security and Authentication

Date: 2026-12-09

## 1. Objective and scope

Validate and harden the existing backend architecture,
application database integration, authentication,
authorization and frontend authentication contracts.

The phase preserves the accepted MATCHPOINT architecture.
Historical implementations are adapted only when compatible
with the current ten-workstream architecture.

## 2. Repository provenance

- Implementation base: 624f21e7421beec2e9be3be7af7b994990876a53.
- Reconciled MAIN: 33080fcc83391405c57ba3c64b92bda011f0aaf2.
- MAIN advanced by 20 commits.
- No overlapping changed files were identified.
- Existing backend architecture and authentication services
  were retained rather than rewritten.
- Historical refresh-token hashing changes from b53ed6b
  were not adopted without migration compatibility evidence.

## 3. Architecture and technologies

- ASP.NET Core targeting net10.0.
- API, Application, Domain and Infrastructure layers.
- EF Core SQL Server provider 10.0.12.
- SQL Server 2022 application database.
- PostgreSQL warehouse accessed through Npgsql and Dapper.
- ASP.NET Core Identity and JWT bearer authentication.
- Separate application and analytical database responsibilities.
- Explicit ClickHouse consumer configuration retained.

## 4. Implementation

- Removed source-controlled development credentials and
  insecure JWT configuration defaults.
- Required externally supplied database connections and
  signing credentials.
- Added fail-closed JWT configuration validation:
  minimum 32 UTF-8 bytes, nonempty issuer and audience,
  and positive token lifetimes.
- Consolidated authentication registration.
- Preserved existing refresh rotation, reuse detection,
  logout and snake_case API contracts.
- Restricted nonrelational database initialization to
  the Testing environment.
- Added an opt-in guarded SQL Server integration fixture.
- Preserved unique InMemory databases for fast regression tests.
- Added SQL Server target validation and rejection tests.

## 5. Problems and confirmed root causes

### Runtime access

The initial implementation environment could not access
Docker or the .NET CLI and could not modify integration
test sources. Acceptance was transferred to the authorized
host environment.

### Test execution integrity

Disposable SDK containers did not share restored NuGet
dependencies. Test commands could exit successfully without
discovering or executing tests.

A dedicated NuGet cache and explicit execution-count
verification resolved this issue. Earlier exit-only results
were rejected as acceptance evidence.

### Warehouse privileges

The historical warehouse connection used an excessively
privileged database identity.

An isolated serving login was provisioned with membership
in matchpoint_serving, read-only defaults and restricted
effective privileges.

An initial provisioning transaction failed its privilege
checks and was rolled back. The subsequent guarded
transaction restored required Gold grants and passed
effective privilege validation.

### API connectivity

The isolated API was initially attached exclusively to
internal Docker networks. Its HTTP listener was active,
but the configured host port was not reachable.

A dedicated noninternal access network restored loopback
connectivity without rebuilding the application.

## 6. Actual acceptance evidence

| Validation | Actual result |
|---|---|
| Solution build | PASSED |
| Unit tests | 57 passed |
| SQL Server integration tests | 26 passed |
| Additional existing-catalog rejection test | 1 passed |
| SQL Server migration | 1 applied |
| SQL Server persistence verification | PASSED |
| Warehouse Gold read checks | 20 passed |
| Warehouse writable relations | 0 |
| Restricted readable relations | 0 |
| Backend health | HTTP 200 |
| Live authentication assertions | 25 passed |
| Git diff check | PASSED |
| Changed-file scope violations | 0 |
| Preliminary secret-pattern candidates | 0 |

The additional existing-catalog rejection test was
temporary. The permanent executed suite contains 83
tests; 84 executions passed including the temporary test.

The final solution was rebuilt after removal of the
temporary test source.

## 7. Database integrity

The SQL Server integration fixture created a new isolated
catalog and applied the actual application migration.

Migration verified:
20261129053656_InitialCreate.

Read-only persistence inspection confirmed:

- Users: 2.
- User profiles: 2.
- Refresh tokens: 3.
- User skills: 1.
- Saved opportunities: 2.

These counts describe the integration-test catalog,
not production application data.

No permanent application or warehouse data was modified.

## 8. Live authentication acceptance

Actual HTTP requests verified:

- Health endpoint.
- Protected endpoints without authentication.
- Invalid registration rejection.
- Successful registration and duplicate rejection.
- Invalid and valid login.
- Refresh-token rotation.
- Rejection of previously used refresh tokens.
- Authenticated user and profile access.
- Independent account identities.
- Invalid JWT rejection.
- Logout and revoked refresh-token rejection.
- Other-account continuity.
- Allowed-origin CORS preflight.
- Authentication response contract.

All 25 recorded HTTP assertions passed.

Logout evidence establishes refresh-token revocation,
not immediate revocation of every issued access token.

## 9. Runtime and reproducibility

Acceptance used an authorized Docker-hosted .NET SDK,
dedicated SQL Server and isolated PostgreSQL warehouse.

The SQL Server fixture requires MATCHPOINT_TEST_SQLSERVER
to identify the dedicated test server and a new catalog
matching the implemented test namespace.

Use the actual SqlServerTestGuard implementation as the
authoritative isolation contract.

Restore dependencies before building and executing tests.
Preserve the NuGet cache across disposable SDK containers.

Representative commands inside the SDK environment:

    dotnet restore MatchPoint.slnx
    dotnet build MatchPoint.slnx --no-restore
    dotnet test tests/MatchPoint.UnitTests/MatchPoint.UnitTests.csproj --no-build
    dotnet test tests/MatchPoint.IntegrationTests/MatchPoint.IntegrationTests.csproj --no-build

A successful process exit alone is insufficient.
Verify discovered and executed test counts and confirm
that the relational fixture used the guarded SQL Server.

Runtime credentials must be injected securely and must
never be included in documentation or diagnostic output.

## 10. Security and limitations

- Isolated warehouse serving-role acceptance passed.
- Production backend serving-login acceptance is pending.
- Isolated SQL Server administrative credentials were used
  for test database provisioning and migrations.
- Production application identity and migration privilege
  separation require deployment validation.
- ClickHouse was disabled only for scoped authentication
  runtime acceptance.
- Full analytical integration is outside this phase evidence.
- Expired JWT and scoped restart persistence acceptance passed; see Section 14.
- Dependency vulnerability audit passed; final Git delivery review remains pending.
- No full-system or production deployment acceptance
  is claimed.

## 11. Runtime continuity

The previously accepted isolated containers were later
found stopped with exit code 137 and OOMKilled=false.

Container definitions, required networks and backend
bind-mounted artifacts remained available.

Docker storage relocation is a plausible explanation,
but the precise shutdown cause was not independently
established.

Historical execution evidence is retained subject to
implementation and runtime compatibility verification.

## 12. Section 21 status

| Status | Result |
|---|---|
| IMPLEMENTATION_STATUS | COMPLETE_SCOPED |
| STATIC_VALIDATION_STATUS | PASSED |
| UNIT_TEST_STATUS | PASSED_57 |
| INTEGRATION_TEST_STATUS | PASSED_26_SQLSERVER |
| RUNTIME_VALIDATION_STATUS | PASSED_ISOLATED |
| LIVE_EXECUTION_STATUS | PASSED_SCOPED_25_ASSERTIONS |
| OPERATIONAL_ACCEPTANCE_STATUS | ACCEPTED_SCOPED_ISOLATED |
| GIT_DELIVERY_STATUS | MERGED_VERIFIED_PR41 |

## 13. Delivery checkpoint

Final security review, remaining applicable acceptance
gates, scoped commit, push, pull request, integration
checks, merge and post-merge verification are pending.

No Git delivery or full-system integration is claimed.


## 14. Final acceptance evidence - 2026-12-09

### Dependency security

- Projects audited: 6.
- Direct and transitive dependencies included.
- Reported vulnerability findings: 0.
- Audit error indicators: 0.
- Audit exit: 0.
- JSON report parsed successfully.
- No dependency changes were required.

### Isolated runtime recovery

- PostgreSQL, SQL Server and API recovered successfully.
- Backend health returned HTTP 200.
- Existing runtime artifacts were reused.
- No application rebuild or upstream service restart.
- No permanent database was targeted.

### Expired JWT acceptance

- Isolated account registration: HTTP 201.
- Original valid JWT: HTTP 200.
- Original cryptographic signature verified.
- Correctly signed expired JWT: HTTP 401.
- Original valid JWT control: HTTP 200.
- Expired JWT acceptance: PASSED.

### Persistence after restart

The isolated live application catalog was inspected
using a standalone Microsoft.Data.SqlClient 6.1.6 probe.

The original probe build failed. Its precise failure
cause was not established. Removing the unnecessary
Infrastructure project dependency enabled successful
standalone execution.

Actual results:

| Metric | Result |
|---|---:|
| Users | 10 |
| User profiles | 10 |
| Saved opportunities | 0 |
| Refresh tokens | 15 |
| Applied migrations | 1 |
| Pre-restart users | 9 |
| Pre-restart refresh tokens | 14 |

Database identity validation passed.
Historical records remained present after restart.
The inspection performed no database writes.

The live application catalog is distinct from the
relational integration-test catalog.

This evidence establishes historical record survival,
not complete before-and-after field-level equality.

### Final scope

WS06-P00 isolated operational acceptance is supported
by the recorded implementation, regression, security,
relational integration and live authentication evidence.

Production identity provisioning, full analytical
integration and deployment acceptance remain separate
downstream gates.

No Git delivery is claimed until the pull request,
merge and post-merge verification are completed.


## 15. Git delivery and post-merge verification

- Pull request: #41.
- Accepted commit: 04cd3abf50029155acf3bb1c06558353d39840cf.
- Merge commit: 0a76bc041c8614e33aea07d5536576c22c14a1b0.
- Merged into main on 2026-12-09.
- Accepted commit and merge commit ancestry verified.
- All 13 phase files were included in the pull request.
- No overlapping upstream file changes were identified.
- No GitHub check runs or commit statuses were recorded.
- Branch protection settings could not be independently inspected.
- Local and isolated live acceptance evidence remains valid within its recorded scope.
- Production deployment and full-system acceptance remain separate gates.

GIT_DELIVERY_STATUS: MERGED_VERIFIED_PR41
