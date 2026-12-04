# MATCHPOINT Airflow ingestion DAGs: behavior and integration contract

Status: acceptance-validated on an isolated warehouse. Not pushed. Items marked **OPEN** are not yet met.
Owners (per `dbt/docs/handoff_andrew_airflow_clickhouse.md`): `airflow/dags/` Andrew; `dbt/` Momen; collection and Bronze ingestion Mahmoud.
Scope: `airflow/dags/ingestion_sources.py`, `ingestion_recover.py`, `ingestion_abandon_orphans.py` and
`airflow/dags/matchpoint_ingestion/` (registry + collector wrapper). No change to `scrapers/` ingestion behavior or
the Data Contract (`CONTRACT_VERSION` 3.0.0). The only collector-owned file touched in this workstream is
`scrapers/source_lock.py` (Linux support), which needs separate approval from its owner.

## 1. DAG inventory

| DAG | Purpose | Trigger | Retries |
|---|---|---|---|
| `ingestion_sources` | Collect selected sources into Bronze, then gate | manual (`schedule=None`) | only a busy source lock (exit 4), 2x / 2 min |
| `ingestion_recover` | Resume persistence of ONE run from its encrypted snapshot (`--recover-run-id`) | manual | none |
| `ingestion_abandon_orphans` | Close runs left `running` by a dead collector | manual, dry run by default | none |

Schedules are not enabled: `config/loading_strategies.json` has `scheduler_enabled: false`, `schedule_status: proposed`.

## 2. The only valid completion signal

`ingestion_sources.gate` fails (`AirflowFailException`) unless, for every selected unit, the collector exited 0, its
JSON summary says `status=completed` and `persistence_status=finalized`, and `bronze.collection_runs.status` is
`completed` for that run id; AND no run anywhere is `running`.

When it passes it returns the handoff payload below. `ready_for_dbt` is **true only for a complete, non-bounded
collection of all eight sources** (nine units: `egyincs` has the endpoints `jobs` and `lp_course`). A bounded test run, or
a run that selected a subset of sources/endpoints, passes the gate with `ready_for_dbt: false` and the reasons in
`not_ready_reasons`, so it can never be mistaken for a completion signal.

| Field | Meaning |
|---|---|
| `handoff_schema_version` | `1` |
| `workflow_run_id` | Airflow `run_id` of this `ingestion_sources` run |
| `source_dag_id` | `ingestion_sources` |
| `logical_date` | logical/run-after time of the Airflow run (may be null for a manual run) |
| `load_strategy` | `bounded`, `recurring` or `full` |
| `bronze_run_ids` | JSON array containing one UUID for every completed unit |
| `sources` | per unit: `source_name`, `collection_scope`, `operation`, `status`, `persistence_status`, `run_id`, `accepted`, `rejected`, `stop_reason` |
| `expected_units` / `all_sources_complete` | the nine units of the registry; true only when all nine completed |
| `git_sha` | commit of the working tree the stack was started from (`-dirty` if uncommitted), or `unknown` |
| `contract_version` / `hash_version` | `3.0.0` / `1`, validated against every persisted collection run |
| `completed_at_utc` | time the gate passed |
| `allow_partial` | always `false`; a partial run closes the gate |
| `ready_for_dbt` / `not_ready_reasons` | the only completion flag, see above |
| `downstream_dag_id` / `trigger_enabled` | `matchpoint_downstream` / `false`: **nothing in this workstream triggers it yet** |

Authentication is supplied externally through `AF_SIMPLE_AUTH_MANAGER_USERS`; credentials are not stored in this repository and the PowerShell helper does not print generated passwords. Rotate the externally managed authentication secret through the approved deployment secret-management process before restarting Airflow.

The downstream compatibility checkpoint consumes `bronze_run_ids` as a JSON array. The upstream payload contains all nine collection-unit run IDs and preserves unit identity in `sources[unit_key]`, including separate `egyincs.jobs` and `egyincs.lp_course` entries. A downstream consumer must process all nine IDs and use that mapping rather than collapsing the two Egyincs units into one source-level ID. Automatic downstream triggering remains disabled.

- `ingestion_recover` and `ingestion_abandon_orphans` ALWAYS return `ready_for_dbt: false`. They are repair
  operations, never a completion signal. Their success means "the operation ran", not "ingestion is valid".
- The downstream DAG re-verifies Bronze itself (no run `running`, the runs it needs `completed`); the payload is evidence,
  not a substitute for that check.
- None of these DAGs trigger dbt or any downstream DAG. The trigger will be added only after the final contract is agreed,
  behind a flag that is off by default.

## 3. Run states and what each DAG may do

| Bronze status | Meaning | `ingestion_sources` | `ingestion_recover` | `ingestion_abandon_orphans` |
|---|---|---|---|---|
| `running`, collector alive | owned by a live process | never touched | never touched (`finish`/`recover` refuse: lock held) | never touched (`owner_alive`) |
| `running`, collector dead, snapshot exists | died during persistence | gate stays closed | resumes persistence from snapshot, same run id | skipped (`has_snapshot_use_recover`) |
| `running`, collector dead, no snapshot | died during collection, nothing persisted | gate stays closed | fails (nothing to recover) | `finish_run(status="aborted", received=0)` |
| `completed` / `partial` / `failed` / `aborted` | finalized | n/a | no-op (`already_finalized`), never reopened | never touched |

Rules enforced by the code:
- A finalized run is never reopened and never re-labelled. `aborted` is used for orphans, never `completed`.
- Partial/failed/aborted runs need a NEW logical collection run (policy: `docs/ingestion_recovery_policy.md`).
  `ingestion_recover` reports `needs_new_collection: true` for them.
- Collection history is preserved: status changes go only through the existing `CollectionRunManager.finish_run`
  (counters are recomputed from persisted outcomes by the collector's own code). No rows are deleted or rewritten.

## 4. Orphan eligibility (all must hold, checked in this order)

0. The shared warehouse lock is obtained (otherwise the whole operation fails with `WarehouseBusy`, nothing changed).
1. `status = 'running'` and `started_at` older than `min_age_minutes`
   (default = longest source timeout + 120 min = `registry.DEFAULT_ABANDON_AGE_MINUTES`).
2. No snapshot for the run (`snapshot_store.exists`), otherwise use `ingestion_recover`.
3. The per-run recovery advisory lock can be taken (`RecoveryLockManager.acquire`, `pg_try_advisory_lock`, non-blocking).
   A live collector holds this lock for its whole execution, so acquiring it proves there is no owner.
   If it is held the run is reported `owner_alive` and left alone.
4. Under the lock, the run is re-read; if it is no longer `running` it is reported `already_finalized`.
5. Under the lock, none of the run's rows exist in observations / history / listings / invalid records (the same
   predicate as `verify_publication_ready`). If any exist the run is reported `has_persisted_evidence_needs_review`
   and left alone.
6. Only then, and only if `dry_run=false`: `finish_run(status="aborted", received=0, error_message=...)`.
   A counter inconsistency makes `finish_run` raise; the run is reported `error` and the task fails.

Why `received=0` is safe: the collector saves its snapshot before any accepted/rejected write, so "no snapshot" means
nothing was persisted for the run.

## 5. Locks and concurrency

| Lock | Owner | Used by these DAGs |
|---|---|---|
| Local source file lock (`source_lock.py`, `MATCHPOINT_LOCK_DIR`) | collector | indirectly (each collector run) |
| Per-source PostgreSQL advisory lock | collector | indirectly |
| Per-run recovery advisory lock (`RecoveryLockManager`) | collector, recover, abandon | yes (liveness proof) |
| Warehouse lock (`ConcurrencyManager`): `ingestion()` shared, `warehouse()` exclusive (taken by `dbt/run_protected.py`) | collectors (shared), dbt (exclusive) | collectors take it themselves; the orphan DAG takes the shared lock for its whole scan (non-blocking) |

Airflow-level limits: pool `mp_collectors` (2 slots), `max_active_runs=1` per DAG, `parallelism=4`.

The orphan DAG runs its entire scan, including every `finish_run`, inside `ConcurrencyManager.ingestion()` (shared
warehouse lock, `timeout=0`, autocommit connection, same lock and order as the collectors: warehouse lock first, then the
per-run lock). If the exclusive holder (dbt publication) is active, the lock is unavailable, the task fails with
`WarehouseBusy`, and no run is changed. Conversely a running scan holds the shared lock only for seconds, so
`run_protected.py` (timeout 30 s) is not delayed in practice. The DAG never takes the exclusive lock.
Acceptance evidence for this behavior: Phase 5d (see section 10).

## 5a. Relationship with `dbt/run_protected.py`

`run_protected.execute_protected` takes the exclusive warehouse lock, then `verify_publication_ready`, which blocks
(exit 5) only when a `running` run already has persisted writes (observations, history, listings or invalid records).
Exit 4 means the exclusive lock was unavailable (ingestion running). Consequences for the Airflow workstreams:

- Our gate is stricter than that check on purpose: ANY run left `running` closes it, including orphans with no writes.
- A `running` orphan WITH persisted writes is exactly what exit 5 reports. It has a snapshot, so the fix is
  `ingestion_recover`, never `ingestion_abandon_orphans` (which refuses it: `has_snapshot_use_recover`, or
  `has_persisted_evidence_needs_review` if writes exist without a snapshot, which should not happen and needs a human).
- dbt needs its own database role and secrets in Airflow (it writes Silver/Gold). The collector role `mpacc_ingest`
  is Bronze-only and exists only in the scheduler environment for collectors. Do not reuse it for dbt.
- `run_protected.py` currently launches `.venv312/Scripts/dbt.exe` (Windows). Linux/Airflow validation of the dbt
  runner is pending on the dbt side; it is outside this workstream.

## 6. Parameters

`ingestion_sources`: `sources` (default all 8), `endpoints` (egyincs: `jobs`, `lp_course`), `load_strategy`
(`bounded` default | `recurring` | `full`), `max_jobs` (5), `max_pages` (1), `allow_bootstrap` (false).
- `bounded` is the acceptance default (explicit small limits). `full` is unbounded.
- `recurring` follows `loading_strategies.json`: egyincs incremental, others full.
- An egyincs endpoint with no checkpoint is **never bootstrapped implicitly**: `--bootstrap` is a FULL history load
  (egyincs `jobs`: about 8.5k listings), so the task fails before starting the collector unless `allow_bootstrap=true`.
  At the acceptance baseline only `lp_course` has a checkpoint. The `jobs` bootstrap is deferred to the real-data
  acceptance run.
- Every CLI flag is explicit (`--storage postgres`, `--load-strategy`, `--mode`): the CLI defaults (json storage,
  bounded 20/10, Wuzzuf html) are traps.

`ingestion_recover`: `run_id` (UUID, required). `ingestion_abandon_orphans`: `min_age_minutes`, `dry_run` (default true).

## 7. Outcome classification of a collector run

The exit code alone is ambiguous (2 = partial, incremental checkpoint not advanced, or an argparse error).
The wrapper uses the final JSON summary line, cross-checked against `bronze.collection_runs`:

| Result | Task outcome |
|---|---|
| exit 0, summary `completed` + `finalized`, warehouse `completed` | success |
| exit 4 (source lock busy, nothing ran) | retry |
| exit 2 with summary (partial) / exit 2 without summary (usage error) | final failure |
| exit 1, 3, 130, killed by signal, timeout | final failure (run id in the message; recover with `ingestion_recover` if a snapshot exists) |
| summary and warehouse disagree | final failure |

No automatic re-collection ever follows a failure: a retry would start a new logical run.

## 8. Environment contract

Only the scheduler container has warehouse credentials, as the least-privilege role `mpacc_ingest` (Bronze only).
Required there: `POSTGRES_*`, `REJECTION_FINGERPRINT_KEY`, `SNAPSHOT_ENCRYPTION_KEY` (64 hex), `SNAPSHOT_DIRECTORY`,
`MATCHPOINT_LOCK_DIR`, `LOCALAPPDATA` (company cache). Persistent volumes: snapshots, locks, localappdata, logs.
The snapshot path derives from host + port + database, so the warehouse identity seen by recovery must equal the one
used for collection. Collectors run from an isolated virtualenv (`/opt/collectors-venv`) built from
`scrapers/requirements.txt`. DAG definitions use UTC, as the downstream handoff requires (section 9 there: lifecycle refresh `15 0,12 * * *` in UTC).

## 9. Diagnostics and secrets

Collector output is not forwarded verbatim. The wrapper emits only structured, allowlisted event metadata and XCom
contains only validated run IDs, statuses, counters and counts. Invalid or arbitrary subprocess output is suppressed;
raw credentials, environment values, connection strings, private URLs and exception text are never emitted. Real keys
live outside the repository (`airflow.env`), never in Git.

## 9a. Alignment with the downstream handoff

| Handoff section | How these DAGs comply |
|---|---|
| 3 Bronze integration | Run status comes from `bronze.collection_runs`, never from exit codes alone. The gate is an explicit decision task (`all_done` evaluation that fails closed), so downstream tasks must depend on its success, not on task completion. |
| 7 Concurrency | `max_active_runs=1` per DAG, pool `mp_collectors`, advisory locks shared with collectors and dbt. A single-slot pool is not treated as workflow ownership. |
| 8 Retry policy | No unconditional retries. Only a classified transient condition (source lock busy, exit 4) is retried. Data-quality and contract failures are final. |
| 9 Timezone, lifecycle | UTC. Missing listings in a bounded collection are never treated as closures; these DAGs do not touch lifecycle. |
| 17 Execution evidence | Run ids, statuses and counters are kept in XCom and task logs without credentials. **OPEN:** archiving Git SHA, runtime versions and dbt artifacts belongs to the warehouse DAG. |
| 18 Idempotency | Recovery resumes the same run id from its snapshot; finalized runs are never reopened. |

## 10. Evidence (isolated acceptance warehouse `mpacc_warehouse` / `matchpoint_dev`)

- 8 sources collected through the scheduler (bounded), gate green, no run left `running`.
- egyincs incremental on `lp_course`: checkpoint advanced, receipt `advanced` with the expected previous run id.
- Recovery DAG on a finished run: `already_finalized`, no writes.
- Collector killed with SIGKILL mid-run: run stayed `running`, no snapshot, advisory locks released, gate failed closed,
  `ingestion_recover` failed (nothing to recover), the orphan was closed as `aborted` through `finish_run`.
- Orphan DAG with a live collector and an orphan at the same time: dry run = `owner_alive` + `would_abort`, real run
  closed only the orphan, the live run finished `completed` on its own.
- Phase 5c: hardening re-parsed and a default-parameter dry run touched nothing (`counts: {}`, `ready_for_dbt: false`).
- Phase 5d: with an exclusive warehouse lock held (as dbt does) the orphan DAG failed with `WarehouseBusy` and the orphan
  stayed `running`; after the lock was released it closed the orphan as `aborted` (`ready_for_dbt: false`).
- `source_lock.py` on Windows: CPython 3.12.10 (win32), 24 tests passed (16 original + 8 cross-platform).
- Unit tests: `tests/airflow/test_runner.py` (command building, classification, recovery, orphan guard order, shared-lock
  and evidence predicates, sanitization, bootstrap approval) and `tests/airflow/test_gate.py` (gate decision, handoff
  payload, completion-signal rules). 62 tests pass.

Not yet tested: full (unbounded) loads and timeouts (timeouts are estimates), egyincs `jobs` bootstrap (deferred to the
real-data acceptance run by decision), killing a collector after its snapshot was written (recover path with a real
snapshot), the original repository suite on Python 3.12 (the image still uses 3.13), the gate payload on a live
Airflow run (the pure logic is unit-tested; the DAG wiring is re-checked after the image rebuild).

## 11. Open items

Approved by the downstream/collection owners: the `source_lock.py` Linux change (Windows behaviour preserved and tested on
both), the orphan-recovery mechanism (never closes a running run; keeps counters and evidence), a shared `airflow/dags/`
folder (each owner maintains their own DAG files), no egyincs full bootstrap for now, and the separate dbt role.

1. **Python 3.12 for the collectors** (the handover's validated runtime): rebuild the image on Python 3.12 and rerun the
   original repository tests. The Airflow image itself may differ from the dbt environment. OPEN.
2. **Downstream trigger:** `matchpoint_downstream`, no independent schedule, triggered after the gate succeeds and the
   shared warehouse lock is released. Not implemented on purpose until the final contract is agreed. OPEN.
3. **Subprocess environment:** the collector subprocess currently inherits the scheduler's environment (including Airflow's
   own secrets). Restrict it to an allow-list of `POSTGRES_*`, `REJECTION_FINGERPRINT_KEY`, `SNAPSHOT_*`,
   `MATCHPOINT_*`, `LOCALAPPDATA`, `TZ`. OPEN (hardening).
4. **Contract and hash versions** are declared constants; verify them against the run rows once the column names are
   confirmed with the collection owner. OPEN.
5. Linux validation of the dbt runner (`run_protected.py`, currently Windows-only) and the pg_locks ownership check:
   owned by the dbt workstream, in progress there.
6. Calibrate timeouts from a measured full load; schedules stay disabled until approved.
