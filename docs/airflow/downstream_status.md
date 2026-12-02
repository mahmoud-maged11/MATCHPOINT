# MATCHPOINT Downstream Airflow Status

This is the checkpoint record for the isolated downstream workstream. It does
not replace executable acceptance evidence. Values in this document are
sanitized; secrets, connection strings, raw Docker metadata, and machine paths
are intentionally excluded.

## Current phase

**VERIFIED - Phase 7 backend release-aware acceptance correction (local checkpoint).**

Phase 6 was accepted remotely at `7d6681a236467e7ce6c763f4bf9cd594a247c146`.
The Phase 7 backend release-evidence checkpoint was pushed and accepted as
`fe75b1ad023ca298c86fcfbfaabf0e17c1bc183f`. The current post-review
consumption-evidence correction is local and intentionally unpushed pending
review.

The framework-neutral downstream lifecycle, Airflow adapter scaffold, protected
dbt callback boundary, Bronze readiness gate, loader monitoring, expected active
release precondition, publication reconciliation, and focused regression tests
are implemented locally. Airflow runtime acceptance, upstream shared handoff
acceptance, live transformations/publication, and Power BI connectivity remain
open.

The follow-up correction also bounds owned subprocess execution, drains output
continuously, cleans up on timeout/cancellation/lock loss, rejects partial Gold
selections for publication, serializes rollback with publication, distinguishes
runtime Git verification from handoff metadata, and checks the intended active
release around backend acceptance. The latest correction additionally rejects
release-ID reuse before candidate mutation, isolates cleanup to artifacts
created by the current loader execution, and terminates owned subprocess trees
on Windows and Linux. Phase 2 centralizes that ownership boundary, uses a
Windows Job Object with kill-on-close when available, retains POSIX process
groups, and verifies the loader's original PostgreSQL session before and after
candidate-table mutation and during batch loading.

Phase 3 carries the external review findings forward. Nested dbt subprocesses
now inherit the original POSIX process group or Windows Job Object instead of
creating a second ownership boundary. Windows Job Object creation is fail
closed with pointer-sized API signatures and is skipped for verified nested
children. Linux group cleanup escalates after the group leader exits so
stubborn descendants cannot escape the root boundary. Candidate ownership is
now represented by a release-scoped manifest; after PostgreSQL session loss,
cleanup requires a fresh publication-lock session and a matching owner token.
Failure to prove ownership preserves candidates for explicit reconciliation.

Phase 4 additionally starts root processes suspended on Windows and resumes them
only after Job Object assignment, so workload execution cannot begin outside
the owned boundary. Linux group inspection excludes zombie processes from the
live descendant set. Retained releases are resolved from release IDs stored in
retained pointer tables rather than pointer table names alone. Fresh PostgreSQL
lock sessions are verified before and after every reconciliation cleanup
action; failed proof preserves artifacts. The existing dbt seed/run/test gate
and loader row-count, fingerprint, key, and publication validation remain the
production quality gates; historical test-count snapshots are not thresholds.

Phase 5 corrects advisory-lock verification and its test contract. PostgreSQL
checks now verify the current backend PID, current database identity, advisory
lock type, requested ExclusiveLock or ShareLock mode, granted status, and
signed bigint classid/objid encoding without reacquiring the lock. Loader
pointer fixtures distinguish valid published metadata from empty, malformed,
duplicated, and unreadable negative cases. Candidate cleanup preserves
artifacts whenever a manifest, owner token, active/retained pointer, or fresh
lock session cannot prove authorized ownership.

The current correction additionally requires explicit persisted candidate
ownership and validation evidence before publication, rejects unauthorized
cleanup artifact names, and rechecks the lock immediately before cleanup,
publication, and rollback mutations. Reconciliation and loader finalization
accumulate unlock/rollback/close cleanup failures so the connection is always
closed and the original lifecycle exception remains primary. The real wrapper
chain test publishes its descendant PID through an atomic readiness-file
replacement, eliminating a fixture-level partial-read race without changing
process ownership assertions.

The latest local correction persists the actual validated Gold table set,
publication eligibility, exact release ID, owner token, and deterministic
candidate suffix in the candidate manifest. Publication requires that persisted
evidence to match the requested release, caller ownership, complete Gold table
set, and expected active-release precondition; diagnostic-only and partial
no-publish candidates remain non-publishable. The expected active release is
captured at protected lifecycle entry, while the backward-compatible public
helper captures it once at lock entry rather than recapturing it after
validation. Rollback verifies the newly acquired publication-lock session
again after retained-pointer resolution and immediately before pointer
exchange. These checks reduce stale-worker risk but do not eliminate the
documented PostgreSQL-to-ClickHouse cross-database atomicity limitation.

Phase 6 adds fail-closed release-management checks without replacing the
existing loader. Active and retained pointers must contain the exact release
ID, the complete Gold table count (20), and published status. Rollback also
requires every immutable Gold release table to exist, revalidates the active
release and the newly acquired PostgreSQL lock after retained-pointer
resolution, and only then exchanges the active pointer. Direct publication
rejects an already-active or already-retained release ID before candidate
mutation. Incomplete, malformed, unpublished, missing, or stale pointer
metadata cannot authorize publication or cleanup. The residual
PostgreSQL-to-ClickHouse atomicity limitation remains explicit: these
preconditions and reconciliation reduce stale-worker risk but cannot make the
final cross-database lock-loss/pointer-exchange window atomic.

## Git and worktree

- **VERIFIED:** Accepted integration baseline is
  `968acea823a06392f24e49a7980db56b6f392b2b`.
- **VERIFIED:** Development branch is `feature/airflow-transform-publish` in
  the dedicated isolated worktree.
- **VERIFIED:** The documentation-only collaboration baseline was pushed as
  `5c7717376d1e1b3b2250bfdcb4ebdb1f7fe9bed0`.
- **VERIFIED:** The publication-evidence correction was pushed as
  `eb80fa0158c562b642f11ff68ded910055da53a6`. The current `load()` correction
  is local and intentionally unpushed pending review.
- **VERIFIED:** The Phase 5 correction was pushed as
  `7f2e7ca85cc52ae4853e57de30363bea6221ddbf`.
- **VERIFIED:** Phase 6 was pushed and accepted as
  `7d6681a236467e7ce6c763f4bf9cd594a247c146`.
- **VERIFIED:** Phase 7 backend release-evidence integration was pushed and
  accepted as `fe75b1ad023ca298c86fcfbfaabf0e17c1bc183f`.
- **VERIFIED:** The current post-review correction is local and intentionally
  unpushed pending review.
- **VERIFIED:** No remote upstream Airflow implementation has been independently
  reviewed in this worktree. Abdelrahman's Phase 5 results remain reported,
  uncommitted/unverified until his implementation is pushed.

## Verified implementation status

- **VERIFIED:** Existing collection, PostgreSQL Bronze/Silver/Gold, dbt Core,
  ClickHouse Loader, atomic active-release publication, analytical backend, and
  OLTP/OLAP separation are reused; they are not rebuilt.
- **VERIFIED:** `airflow/dags/downstream_orchestration.py` contains the
  framework-neutral, independently testable downstream lifecycle.
- **VERIFIED:** `airflow/dags/matchpoint_downstream.py` is a thin adapter with
  no independent schedule and Airflow compatibility imports.
- **VERIFIED:** `dbt/run_protected.py` retains one PostgreSQL connection and
  exclusive warehouse advisory lock across dbt seed/run/test and the loader
  callback. Session verification occurs before and after the callback.
- **VERIFIED:** The loader is monitored through its original lock-owning
  session. Its stdout/stderr are continuously drained with bounded capture. It
  is terminated on timeout, cancellation, or lock loss and is never allowed to
  reconnect and assume the advisory lock survived.
- **VERIFIED:** The loader checks the expected active release while holding its
  existing publication advisory lock. First publication requires pointer
  absence; a mismatch fails closed before pointer exchange.
- **VERIFIED:** Uncertain publication is reconciled from the actual active
  pointer. A newer/different pointer causes failure without automatic retry,
  overwrite, or rollback.
- **VERIFIED:** Partial Gold table selections remain available for diagnostic
  or no-publish workflows, but a publication attempt must contain the complete
  Gold table set. The existing loader remains the release owner.
- **VERIFIED:** Existing active, retained, or candidate artifacts for a release
  ID cause a fail-closed collision before any candidate table is changed.
  Failure cleanup tracks only candidate artifacts created by the current
  execution; active and retained releases are never cleanup targets.
- **VERIFIED:** Candidate cleanup after publication-session loss is not based
  on locally recorded table names. A release-scoped ownership manifest is
  checked under a newly acquired publication lock; active, retained, or
  mismatched-owner candidates are preserved.
- **VERIFIED:** Retained-release collision and rollback resolution inspect the
  release ID stored inside every retained pointer, including pointers whose
  table name does not match the release ID. Existing empty, malformed, or
  unreadable active-pointer metadata fails closed rather than authorizing first
  publication.
- **VERIFIED:** Reconciliation verifies the newly acquired PostgreSQL session
  before pointer inspection, before ownership checks, before each ClickHouse
  drop, and after each drop. Session or serialization uncertainty prevents
  further destructive cleanup.
- **VERIFIED:** Candidate manifests persist the actual validated table set and
  an explicit publication-eligibility flag. Publication rejects partial,
  diagnostic-only, stale, mismatched-release, mismatched-owner, and
  mismatched-suffix evidence without changing the active pointer.
- **VERIFIED:** Candidate suffixes are deterministic and bound to the exact
  release ID. Cleanup authorizes each artifact from persisted manifest evidence
  rather than trusting caller-supplied or locally recorded table names.
- **VERIFIED:** The protected lifecycle captures the expected active release
  before candidate creation and transformation. The rollback path rechecks
  lock ownership after retained-pointer resolution before exchange.
- **VERIFIED:** The actual `load()` entry path retains the captured expected
  active release through validation and publication; it no longer reassigns
  that precondition from CLI arguments after validation. A pointer change during
  validation blocks publication, while first publication with an absent pointer
  remains valid. The load-path fixture also returns distinct read-only session
  and ten-field `pg_locks` metadata, matching production ownership checks.
- **VERIFIED:** Every supported loader publication and rollback entry point uses
  the shared publication lock and validates actual lock ownership and release
  metadata before pointer mutation. Ownership verification never reacquires
  the advisory lock.
- **VERIFIED:** Fresh reconciliation connections roll back and close on both
  success and failure. Cleanup or reconciliation errors do not replace the
  original ownership or session-loss failure.
- **VERIFIED:** The loader publication advisory lock is acquired before
  candidate-table creation and remains held through validation and publication,
  preventing concurrent workers from modifying one another's candidate names.
- **VERIFIED:** Publication and retained-pointer rollback use the same
  PostgreSQL publication advisory lock without nested lock acquisition.
- **VERIFIED:** Bronze readiness now requires unique requested run IDs,
  persisted finalized runs, UTC completion timestamps, exact contract/hash
  versions, and coverage of all eight supported sources.
- **VERIFIED:** `git_sha: "unknown"` is rejected as verified production
  provenance. A syntactically valid SHA is still metadata until the runtime
  checkout independently verifies and matches it.
- **VERIFIED:** Backend acceptance can require the expected active release and
  checks the pointer immediately before and after each endpoint request. These
  pointer checks remain supplementary evidence.
- **VERIFIED:** `GetActiveReleaseAsync` validates and pins one publishable
  active pointer per request, but pointer resolution alone does not authorize
  release evidence. Analytical `QueryAsync` confirms consumption only after
  the release-specific request succeeds and its rows are deserialized.
- **VERIFIED:** The scoped request context permanently becomes invalid after
  conflicting release evidence, even if the caller handles the exception.
  Middleware therefore suppresses the evidence header for an otherwise
  successful response from an invalid request.
- **VERIFIED:** The real ASP.NET Core TestServer regression covers successful
  release-specific consumption, pointer resolution without analytical
  consumption, failed analytical queries, missing/inconsistent evidence,
  conflicting evidence followed by HTTP 200, and independent concurrent
  request evidence. The public response body, status, routes, and API
  contracts are unchanged.
- **UNVERIFIED:** Live ASP.NET-to-ClickHouse request evidence across all eleven
  analytical endpoints remains pending isolated backend acceptance. Pointer
  checks alone are not treated as proof of release consumption.
- **UNVERIFIED:** Power BI live connectivity and refresh.
- **UNVERIFIED:** Airflow 3.3.2 runtime import, operator execution, scheduler,
  LocalExecutor, and Linux execution in the upstream environment.

Historical acceptance counts, including the 483 versus 461 dbt-test-count
discrepancy, are evidence snapshots only. They are not runtime thresholds and
were not used as acceptance criteria for the focused tests below.

## Downstream entry interface

### Implemented

- **VERIFIED:** DAG ID is `matchpoint_downstream`.
- **VERIFIED:** The DAG is externally triggered; `schedule=None`, `catchup` is
  disabled, and `max_active_runs=1`. Upstream owns scheduling.
- **PROPOSED/COMPATIBILITY:** Airflow 3.3.2 CLI trigger shape is:

  ```text
  airflow dags trigger matchpoint_downstream --conf '<JSON>'
  ```

  This command has not been executed against the uncommitted upstream runtime.
- **VERIFIED:** Current `dag_run.conf` fields are:

  ```json
  {
    "workflow_run_id": "upstream-logical-run-2026-12-01T100000Z",
    "bronze_run_ids": [
      "00000000-0000-0000-0000-000000000001",
      "00000000-0000-0000-0000-000000000002",
      "00000000-0000-0000-0000-000000000003",
      "00000000-0000-0000-0000-000000000004",
      "00000000-0000-0000-0000-000000000005",
      "00000000-0000-0000-0000-000000000006",
      "00000000-0000-0000-0000-000000000007",
      "00000000-0000-0000-0000-000000000008"
    ],
    "git_sha": "0123456789abcdef0123456789abcdef01234567",
    "contract_version": "3.0.0",
    "hash_version": 1,
    "allow_partial": false
  }
  ```

  The UUIDs and commit value are sanitized examples only.
- **VERIFIED:** `workflow_run_id` from `conf` is preferred as the stable
  logical identity. For backward compatibility, the adapter falls back to
  Airflow `dag_run.run_id` when the field is absent. Shared production
  acceptance must provide the upstream logical identity explicitly; a new
  Airflow run ID alone cannot prove that two duplicate triggers represent the
  same workflow.
- **VERIFIED:** `bronze_run_ids` must be a non-empty list of unique UUIDs. The
  persisted query must return exactly those runs, with one run for each of:
  `wuzzuf`, `forasna`, `egyincs`, `itida`, `nti`, `bayt`, `devpost`, and
  `un_volunteers`.
- **VERIFIED:** Valid collection states are `completed`, or `partial` only
  when `allow_partial` is the JSON boolean `true`. `running`, `failed`,
  `aborted`, missing, duplicate, and incomplete source coverage block
  publication. `allow_partial` never authorizes missing required sources.
- **VERIFIED:** `contract_version` and positive `hash_version` must match the
  persisted Bronze records. `finished_at` must be a timezone-aware UTC value.
- **VERIFIED:** `git_sha` must be 7-64 hexadecimal characters. The sentinel
  `unknown` is not accepted as verified provenance.
- **VERIFIED:** There is no implemented `handoff_schema_version` field yet.
  `contract_version` is the Data Contract version, not a handoff-schema
  version.

### Proposed and coordination-dependent

- **PROPOSED:** The final upstream handoff should add an agreed schema version,
  completion decision, required-source status map, UTC completion time, and a
  stable logical workflow identity. The exact names and requiredness must be
  finalized only after Abdelrahman's implementation is pushed and inspected.
- **PROPOSED:** Upstream must release its shared ingestion/collection lock
  before downstream attempts the exclusive warehouse lock. The downstream
  lifecycle cannot safely infer release of an unobserved upstream lock.
- **BLOCKED:** Final stale-run semantics require the upstream handoff identity
  and persisted linkage to be reviewed. Current gates reject unfinished,
  failed, aborted, duplicate, and missing-source runs, but cannot infer a
  business-level batch age or upstream handoff linkage that is not persisted.

## Exact reusable interfaces

### dbt Core

```text
<dbt-python> dbt/run_dbt.py debug --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py parse --profiles-dir <profiles> --target <target> --warn-error --no-use-colors
<dbt-python> dbt/run_dbt.py seed --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py run --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py test --profiles-dir <profiles> --target <target> --warn-error --no-use-colors
```

**VERIFIED:** The protected wrapper executes seed, run, and test on the same
lock-owning PostgreSQL connection and invokes the loader before releasing that
lock. No full-refresh is added to the normal path.

### ClickHouse Loader

```text
<loader-python> clickhouse_loader/gold_loader.py --release-id <safe-id> --batch-size 5000
<loader-python> clickhouse_loader/gold_loader.py --release-id <safe-id> --expected-active-release <expected-id>
<loader-python> clickhouse_loader/gold_loader.py --release-id <safe-id> --expect-no-active-release
```

**VERIFIED:** The existing loader owns extraction, validation, fingerprint and
parity checks, publication locking, and atomic active-pointer exchange. The
expected-release flags are preconditions, not a competing release manager.
There is no supported rollback CLI; the existing internal retained-pointer
recovery remains the loader owner and now uses the same publication lock.

## Current task graph

```text
external upstream trigger
  -> validate_environment_and_run_identity
  -> protected Bronze gate
  -> protected dbt seed/run/test
  -> protected existing ClickHouse Loader
  -> active-release verification/reconciliation
  -> backend analytical-consumption verification
  -> pipeline completion
```

**VERIFIED:** The implemented adapter uses this dependency order and does not
create a competing refresh schedule. **UNVERIFIED:** Airflow 3.3.2 execution
of the adapter in Abdelrahman's runtime. **BLOCKED:** Final backend release
consumption acceptance requires release-aware evidence from the actual backend
request path.

## Reliability and safety decisions

- **VERIFIED:** Lifecycle-wide serialization is required from Bronze readiness
  through publication. Task-level serialization alone is insufficient.
- **VERIFIED:** Original PostgreSQL session ownership is monitored; no silent
  reconnect is permitted.
- **VERIFIED:** Expected active-release capture occurs before transformation.
  The precondition and pointer exchange are serialized by the loader's
  existing publication advisory lock.
- **VERIFIED:** A lost lock terminates the loader and fails closed. An uncertain
  outcome is reconciled before any recovery decision; no unsafe automatic retry
  or rollback is performed.
- **VERIFIED:** Subprocess timeout and cancellation cleanup is limited to the
  process tree rooted at the process created by the orchestration call;
  Windows uses bounded `taskkill /T` cleanup and Linux uses a dedicated
  process group. Unrelated processes are not targeted.
- **VERIFIED:** `dbt/run_dbt.py` now uses bounded child execution and cleanup;
  the downstream wrapper propagates the owned process-tree boundary to the
  dbt child.
- **VERIFIED:** `matchpoint_process_tree.py` provides the shared ownership
  boundary. Windows uses a Job Object with bounded fallback cleanup; POSIX
  uses a dedicated process group and can clean descendants after the group
  leader exits. Cleanup remains rooted in the process created by the caller.
- **VERIFIED:** Nested `run_dbt.py` execution does not create a second Windows
  Job Object or POSIX process group. Real Windows wrapper-to-dbt tests cover
  normal completion, forced outer-wrapper termination, stubborn descendants
  after parent exit, and unrelated-process survival.
- **VERIFIED:** The ClickHouse Loader checks the original PostgreSQL
  publication-lock session before and after candidate creation, around batch
  mutations, and before and after pointer exchange. Owned candidate cleanup
  remains isolated and does not reconnect or assume the lock survived.
- **VERIFIED:** The existing last-known-good active pointer is preserved on
  pre-publication failure and a newer pointer is never overwritten.
- **VERIFIED:** Phase 4 retains the existing complete dbt quality gate:
  protected `seed`, `run`, and `test` execute in order on the same lock-owning
  connection, with dbt test warnings promoted to failures; the existing loader
  then validates all Gold tables before publication. Diagnostic subsets remain
  available only for no-publish or dry-run workflows.
- **UNVERIFIED/LIMITATION:** PostgreSQL advisory-lock ownership and ClickHouse
  atomic pointer exchange are separate systems. Polling and the active-release
  precondition reduce stale publication risk but do not establish cross-database
  atomicity across the final lock-loss/pointer-exchange race.

## Focused test evidence

- **VERIFIED in this session:** Previously failing protected lifecycle test:
  1 passed.
- **VERIFIED in this session:** Focused suite covering downstream orchestration,
  protected warehouse lifecycle, and loader contract regressions: 40 passed in
  0.12 seconds before the adapter typing hardening; the current rerun is
  recorded below.
- **VERIFIED in this session:** After adapter typing and handoff-identity
  regression coverage were added, the same focused suite passed 43 tests in
  0.12 seconds.
- **VERIFIED in this session:** The follow-up focused suite passed 59 tests in
  0.21 seconds, covering bounded output execution, owned-process cleanup,
  runtime provenance matching, intended-release backend checks, complete Gold
  publication selection, release collision/cleanup isolation, process-tree
  cleanup, and shared-lock rollback.
- **VERIFIED in this session:** Real Windows process-tree tests passed 2 tests
  in 0.22 seconds. They proved descendant survival after parent exit, owned
  descendant termination, and unrelated-process survival using retained
  synchronization handles.
- **VERIFIED in this session:** The affected focused regression suite passed
  62 tests in 0.39 seconds, including loader publication-session loss during
  candidate creation and owned-only cleanup.
- **VERIFIED in this session:** The three real wrapper-to-dbt lifecycle
  scenarios passed on Windows: normal completion without surviving
  descendants, forced outer-wrapper termination, and stubborn descendant
  cleanup after root exit.
- **VERIFIED in this session:** The complete loader contract suite passed 25
  tests, and the focused process/dbt/loader regression suite passed 32 tests in
  0.91 seconds. This includes fresh-lock acquisition, owner-token checks,
  active/retained preservation, mismatched-owner preservation, connection
  rollback/closure, and original-error preservation.
- **VERIFIED in this session:** The first-publication pointer-state correction
  passed its failing regression first, then the complete loader suite passed
  32 tests. Coverage includes absent, existing, matching, mismatched, empty,
  malformed, multi-row, and unreadable active-pointer metadata.
- **VERIFIED in this session:** The applicable downstream, loader, process-tree,
  dbt-runner, and protected-warehouse focused suite passed 78 tests in 1.33
  seconds. The separate PostgreSQL integration test module remains unexecuted;
  an explicitly approved isolated database is still required.
- **VERIFIED in this session:** The five manifest-schema regressions passed first
  after aligning valid FakeClickHouse fixtures with persisted JSON table sets,
  explicit eligibility, release identity, owner token, and deterministic
  suffix metadata. Negative cases for missing, malformed, outdated, and
  mismatched manifests remain fail-closed.
- **VERIFIED in this session:** Six new publication-safety regressions passed,
  covering diagnostic-only and partial validation evidence, mismatched suffix
  and release identity, expected-release capture, and lock loss after retained
  pointer resolution. Each asserted no active-pointer exchange.
- **VERIFIED in this session:** The complete ClickHouse Loader contract suite
  passed 47 tests. The complete affected downstream regression suite passed
  109 tests in 1.93 seconds, including the loader, protected dbt, process-tree,
  concurrency, and downstream orchestration tests.
- **VERIFIED in this session:** The two new `load()` regressions passed first.
  They cover omitted CLI expected-release capture with a pointer change during
  validation, and valid first publication when the active pointer is absent.
  The actual entry path also exposed and received the missing `re` import.
- **VERIFIED in this session:** The four connection-reconciliation regressions
  passed first. They now assert one unlock attempt where applicable, rollback
  before exactly one close, close after unlock/rollback failures, preservation
  of the original ownership exception, and protection of active, retained,
  and unverified candidates.
- **VERIFIED in this session:** The real stubborn wrapper-to-dbt chain test
  passed first after the readiness signal was made atomic; the complete
  process/dbt/loader/protected-warehouse/concurrency focused suite passed
  101 tests. No arbitrary sleep, assertion removal, live transformation, or
  publication was introduced.
- **VERIFIED in this session:** The dedicated Python 3.12 test environment
  passed `pip check`; pinned scraper imports and
  `tests.test_final_concurrency_contract` imported successfully, and pytest
  collected all 80 tests before the additional ownership regressions.
- **VERIFIED:** The lifecycle reconciliation regression asserts initial release
  capture, exactly one loader invocation, lock-loss detection, one
  post-failure reconciliation, no retry/rollback argument, and refusal to
  overwrite a distinct newer release.
- **VERIFIED in this session:** The six initial Phase 6 pointer/rollback
  regressions were corrected by aligning valid FakeClickHouse metadata and
  complete 20-table rollback fixtures; negative incomplete, malformed,
  unpublished, and missing-table cases remain fail-closed. The `load()` stale
  pointer regression now uses an explicit validation lifecycle event instead
  of a read-count trigger, and proves the captured `r0` precondition rejects a
  pointer changed during validation without exchange or incomplete PostgreSQL
  cleanup.
- **VERIFIED in this session:** Twelve focused Phase 6 pointer and rollback
  regressions passed, the complete ClickHouse Loader contract suite passed 53
  tests, and the affected downstream regression suite passed 115 tests in
  2.09 seconds. These are isolated mocked/unit and subprocess results; no
  live database write, transformation, or publication was performed.
- **VERIFIED in this session:** The focused Python downstream orchestration
  verifier passed 33 tests, including all eleven analytical routes and
  missing, duplicate, malformed, ambiguous, and mismatched response evidence.
- **VERIFIED in this session:** The final affected Python downstream regression
  suite passed 121 tests in 2.14 seconds at the accepted Phase 7 checkpoint.
  The correction changes only backend release-evidence code, backend tests,
  and this status record, so that Python evidence remains applicable. No live
  database write, transformation, or publication was performed.
- **VERIFIED in this session:** The API release-evidence TestServer regression
  passed 4 tests after the correction. It exercised the real ASP.NET Core
  response-start lifecycle, successful release-specific consumption,
  pointer-only resolution without emission, failed-query behavior,
  missing/inconsistent fail-closed behavior, handled conflict with HTTP 200,
  concurrent request isolation, and unchanged response body/status.
- **VERIFIED in this session:** In the disposable .NET 10 SDK environment,
  all required project assets were present, the API build passed with zero
  warnings and zero errors, and the complete backend unit suite passed 54/54.
  The focused ClickHouse client tests passed 16/16. No live database or
  publication was accessed.
- **UNVERIFIED:** No live transformation, publication, database write, Docker
  mutation, or Airflow runtime test was executed during this correction.

## Changed files at this checkpoint

- **VERIFIED:** `airflow/dags/downstream_orchestration.py`
- **VERIFIED:** `airflow/dags/matchpoint_downstream.py`
- **VERIFIED:** `airflow/tests/test_downstream_orchestration.py`
- **VERIFIED:** `dbt/run_protected.py`
- **VERIFIED:** `tests/test_protected_warehouse.py`
- **VERIFIED:** `scrapers/storage/concurrency.py`
- **VERIFIED:** `clickhouse_loader/gold_loader.py`
- **VERIFIED:** `clickhouse_loader/test_gold_loader.py`
- **VERIFIED:** `tests/test_run_dbt.py`
- **VERIFIED:** `matchpoint_process_tree.py`
- **VERIFIED:** `tests/test_process_tree_real.py`
- **VERIFIED:** `docs/airflow/downstream_status.md`
- **VERIFIED:** `.gitignore` (dedicated local test environment only)
- **VERIFIED:** `backend/src/MatchPoint.Api/Middleware/ClickHouseReleaseEvidenceMiddleware.cs`
- **VERIFIED:** `backend/src/MatchPoint.Infrastructure/Persistence/ClickHouse/ClickHouseReleaseRequestContext.cs`
- **VERIFIED:** `backend/src/MatchPoint.Api/Program.cs`
- **VERIFIED:** `backend/src/MatchPoint.Infrastructure/DependencyInjection.cs`
- **VERIFIED:** `backend/src/MatchPoint.Infrastructure/Persistence/ClickHouse/ClickHouseAnalyticsClient.cs`
- **VERIFIED:** `backend/tests/MatchPoint.UnitTests/ClickHouseAnalyticsClientTests.cs`
- **VERIFIED:** `backend/tests/MatchPoint.UnitTests/MatchPoint.UnitTests.csproj`
- **VERIFIED:** `backend/tests/MatchPoint.IntegrationTests/ClickHouseReleaseEvidenceMiddlewareTests.cs`
- **UNMODIFIED:** `AGENTS.md`, Data Contract, backend public contracts, Docker
  services, databases, volumes, and unrelated worktree files.

For the current post-review correction, the changed files are limited to the
backend release-evidence context, client and middleware, their unit and
integration tests, and this status record. The Python verifier and its tests
were not changed.

## Remaining tasks, risks, and blockers

- **BLOCKED:** Inspect Abdelrahman's pushed upstream implementation before
  finalizing the versioned handoff schema and lock-release interface.
- **UNVERIFIED:** Airflow 3.3.2/Python 3.13.15 DAG import and execution in the
  shared runtime; the downstream test environment intentionally does not install
  Airflow.
- **UNVERIFIED:** Linux compatibility of the final protected entry point and
  source-lock implementation until the upstream changes are pushed.
- **VERIFIED in this session:** Linux process-group tests executed in a
  disposable read-only, network-isolated project image. Direct ownership and
  unrelated-process tests passed; normal wrapper completion, forced outer
  termination, stubborn descendant cleanup, and the combined fresh-directory
  run all passed. Diagnostics showed matching outer/descendant process-group
  and session IDs; post-cleanup zombies were classified as non-live.
- **UNVERIFIED:** Shared real-data end-to-end execution and live backend
  verification against the resulting release.
- **UNVERIFIED:** Runtime provenance verification in the deployed Airflow
  image; the checkout must contain the declared commit or deployment must
  provide an independently verified equivalent.
- **UNVERIFIED:** Power BI live connectivity, refresh, and release-consumer
  compatibility.
- **RISK:** The residual cross-database atomicity limitation described above
  requires operational reconciliation, not a claim of elimination.
- **RISK:** The historical 483 versus 461 test-count discrepancy remains a
  documentation/evidence reconciliation item, not a hardcoded threshold.
- **RISK:** Process-tree cleanup is bounded and rooted at an explicitly owned
  process boundary. Windows and disposable Linux evidence now cover the local
  implementation; the final deployed Airflow process boundary remains
  unverified.

## Next implementation step

Prepare this local Phase 7 consumption-evidence correction for external
review. The current local diff has not been pushed. Then review the pushed
upstream DAGs, lock implementation, persisted handoff fields, and runtime
configuration when available; agree the final handoff schema, add only the
required adapter validation, and perform Airflow 3.3.2 DAG import plus
isolated real-data backend acceptance with coordinated ownership.

## Questions requiring architectural review

1. What exact upstream handoff schema version and field names are committed?
2. How is the stable logical workflow identity persisted and deduplicated across
   duplicate triggers and retries?
3. What explicit signal proves the upstream shared warehouse lock is released?
4. What isolated PostgreSQL and ClickHouse environments are approved for the
   coordinated write-capable acceptance run?
5. What Power BI refresh/client evidence is required for final acceptance?

## Classification legend

- **VERIFIED:** Supported by inspected code or an actually executed check.
- **PROPOSED:** Design awaiting implementation or owner decision.
- **UNVERIFIED:** Not executed or not independently evidenced.
- **BLOCKED:** Unsafe to complete until the named prerequisite exists.
