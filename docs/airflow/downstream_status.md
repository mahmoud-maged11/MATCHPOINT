# MATCHPOINT Downstream Airflow Status

This is the checkpoint record for the isolated downstream workstream. It does
not replace executable acceptance evidence. Values in this document are
sanitized; secrets, connection strings, raw Docker metadata, and machine paths
are intentionally excluded.

## Current phase

**VERIFIED - Phase 1 protected downstream orchestration and regression hardening.**

The framework-neutral downstream lifecycle, Airflow adapter scaffold, protected
dbt callback boundary, Bronze readiness gate, loader monitoring, expected active
release precondition, publication reconciliation, and focused regression tests
are implemented locally. Airflow runtime acceptance, upstream shared handoff
acceptance, live transformations/publication, and Power BI connectivity remain
open.

## Git and worktree

- **VERIFIED:** Accepted integration baseline is
  `968acea823a06392f24e49a7980db56b6f392b2b`.
- **VERIFIED:** Development branch is `feature/airflow-transform-publish` in
  the dedicated isolated worktree.
- **VERIFIED:** The documentation-only collaboration baseline was pushed as
  `5c7717376d1e1b3b2250bfdcb4ebdb1f7fe9bed0`.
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
  session. It is terminated on lock loss and is never allowed to reconnect and
  assume the advisory lock survived.
- **VERIFIED:** The loader checks the expected active release while holding its
  existing publication advisory lock. First publication requires pointer
  absence; a mismatch fails closed before pointer exchange.
- **VERIFIED:** Uncertain publication is reconciled from the actual active
  pointer. A newer/different pointer causes failure without automatic retry,
  overwrite, or rollback.
- **VERIFIED:** Bronze readiness now requires unique requested run IDs,
  persisted finalized runs, UTC completion timestamps, exact contract/hash
  versions, and coverage of all eight supported sources.
- **VERIFIED:** `git_sha: "unknown"` is rejected as verified production
  provenance.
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
recovery remains the loader owner.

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
of the adapter in Abdelrahman's runtime.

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
- **VERIFIED:** The existing last-known-good active pointer is preserved on
  pre-publication failure and a newer pointer is never overwritten.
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
- **VERIFIED:** The lifecycle reconciliation regression asserts initial release
  capture, exactly one loader invocation, lock-loss detection, one
  post-failure reconciliation, no retry/rollback argument, and refusal to
  overwrite a distinct newer release.
- **UNVERIFIED:** No live transformation, publication, database write, Docker
  mutation, or Airflow runtime test was executed during this correction.

## Changed files at this checkpoint

- **VERIFIED:** `airflow/dags/downstream_orchestration.py`
- **VERIFIED:** `airflow/dags/matchpoint_downstream.py`
- **VERIFIED:** `airflow/tests/test_downstream_orchestration.py`
- **VERIFIED:** `dbt/run_protected.py`
- **VERIFIED:** `tests/test_protected_warehouse.py`
- **VERIFIED:** `clickhouse_loader/gold_loader.py`
- **VERIFIED:** `clickhouse_loader/test_gold_loader.py`
- **VERIFIED:** `.gitignore` (dedicated local test environment only)
- **UNMODIFIED:** `AGENTS.md`, Data Contract, backend contracts, Docker
  services, databases, volumes, and unrelated worktree files.

## Remaining tasks, risks, and blockers

- **BLOCKED:** Inspect Abdelrahman's pushed upstream implementation before
  finalizing the versioned handoff schema and lock-release interface.
- **UNVERIFIED:** Airflow 3.3.2/Python 3.13.15 DAG import and execution in the
  shared runtime; the downstream test environment intentionally does not install
  Airflow.
- **UNVERIFIED:** Linux compatibility of the final protected entry point and
  source-lock implementation until the upstream changes are pushed.
- **UNVERIFIED:** Shared real-data end-to-end execution and backend verification
  against the resulting release.
- **UNVERIFIED:** Power BI live connectivity, refresh, and release-consumer
  compatibility.
- **RISK:** The residual cross-database atomicity limitation described above
  requires operational reconciliation, not a claim of elimination.
- **RISK:** The historical 483 versus 461 test-count discrepancy remains a
  documentation/evidence reconciliation item, not a hardcoded threshold.

## Next implementation step

Review the pushed upstream DAGs, lock implementation, persisted handoff fields,
and runtime configuration when available. Then agree the final handoff schema,
add only the required adapter validation, and perform Airflow 3.3.2 DAG import
and isolated real-data acceptance with coordinated ownership.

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
