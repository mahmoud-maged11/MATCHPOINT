# MATCHPOINT Downstream Airflow Status

Status is maintained for the isolated downstream workstream. This file is a
checkpoint record, not a replacement for executable acceptance evidence.

## Current phase

**VERIFIED — Phase 0 audit complete; implementation not started.**

The audit inspected Git synchronization, the approved integration baseline,
the dbt project and execution contract, the existing ClickHouse Loader and
release contract, backend analytical consumers, acceptance documentation, and
sanitized host/container metadata. No dbt transformation, loader publication,
database write, full acceptance suite, or push was performed in Phase 0.

## Git and worktree

- **Base commit — VERIFIED:** `968acea823a06392f24e49a7980db56b6f392b2b`
  (`feat(clickhouse): add release-pinned analytical integration and loader`).
- **Development branch — VERIFIED:** `feature/airflow-transform-publish`.
- **Worktree — VERIFIED:** dedicated isolated worktree; local machine path is
  intentionally omitted from shared documentation.
- **Worktree state — VERIFIED:** clean at the audit checkpoint before these
  documentation files were created and tracking `origin/feature/backend-integration`.
- **Approved remote integration — VERIFIED:**
  `origin/feature/backend-integration` still resolves to `968acea` after the
  completed `git fetch origin --prune`; the accepted commit is its tip and is
  therefore an ancestor.
- **Proposed branch history — VERIFIED:** no local or remote branch existed
  before this isolated branch was created.
- **Other refs — VERIFIED:** remote refs for data collection, data warehouse,
  orchestration, backend, ClickHouse, and ClickHouse benchmarks exist. They
  were inspected as references only; no unapproved branch was merged.

## Verified implementation status

### Completed and reusable

- **VERIFIED:** Python collection framework and Bronze schema/migrations are
  present in the approved baseline.
- **VERIFIED:** dbt Core Silver and Gold project is present with 44 models,
  five seeds, and the reviewed synthetic quality evidence of 483 passing
  tests. A handoff inventory still reports 461 tests; this documentation
  discrepancy must be reconciled against the latest executed artifact before
  it is used as an automated threshold.
- **VERIFIED:** Silver/intermediate/staging materializations and Gold table
  materializations are defined in `dbt/dbt_project.yml`; incremental models
  are not implemented and `--full-refresh` is not required for normal runs.
- **VERIFIED:** ClickHouse Loader, 20-table Gold mapping, repeatable-read
  extraction, type conversion, null/JSON handling, row/key/fingerprint
  validation, staging releases, active-release pointer publication, and
  advisory locking are implemented.
- **VERIFIED:** Analytical backend repositories use the active-release pointer
  and preserve PostgreSQL-backed transactional/application behavior.
- **VERIFIED:** Latest ClickHouse acceptance documentation records all 20
  tables validated, atomic pointer publication, rollback/concurrency evidence,
  backend analytical acceptance, and unchanged API contracts.
- **UNVERIFIED:** Power BI live gateway/client connectivity and refresh.
- **UNVERIFIED:** Linux/Airflow runtime execution and production scheduling.
- **UNVERIFIED:** Complete real-data collection-to-Bronze-to-Airflow-to-
  ClickHouse execution.

### Phase 0 findings

- **VERIFIED:** Airflow is currently a scaffold (`airflow/dags/.gitkeep`),
  not an implemented production DAG set.
- **VERIFIED:** No Airflow dependency definition or runtime deployment is
  present in the approved baseline.
- **VERIFIED:** The standard dbt runtime contract is Python 3.12.x,
  `dbt-core==1.12.7`, and `dbt-postgres==1.11.0`. A dedicated local dbt
  environment is documented; this audit did not install or revalidate it.
- **VERIFIED:** Docker/runtime inspection was performed with allowlisted,
  sanitized metadata only. No container, volume, database, or configuration was
  modified. Executable dbt/Airflow validation still requires a confirmed
  dedicated runtime and explicitly owned isolated acceptance environments.

## Completed tasks

- **VERIFIED:** Fetched `origin` with pruning.
- **VERIFIED:** Inspected current branch, HEAD, remotes, branches, worktrees,
  and remote-tracking refs.
- **VERIFIED:** Confirmed the accepted baseline ancestry and created the
  isolated development branch/worktree.
- **VERIFIED:** Audited repository architecture, dbt interfaces, model
  materializations, quality gates, ClickHouse Loader interfaces, publication,
  rollback helper, consumer contract, and acceptance evidence.
- **VERIFIED:** Added durable project guidance in `AGENTS.md`.
- **VERIFIED:** Added this downstream checkpoint status file.

## Remaining tasks

- **PROPOSED:** Agree the upstream Bronze-ready signal and machine-readable
  collection-run handoff with Abdelrahman.
- **PROPOSED:** Implement a minimal downstream DAG using the existing dbt
  runner and loader, with explicit gate tasks, workflow-level concurrency,
  retries only for classified transient failures, evidence archiving, and
  sanitized run metadata.
- **PROPOSED:** Add isolated unit/contract tests for task gates, idempotent
  duplicate triggers, failure blocking, release consistency, and recovery.
- **PROPOSED:** Validate against an isolated PostgreSQL acceptance database and
  disposable ClickHouse release only after identity and ownership checks.
- **PROPOSED:** Perform backend analytical-consumption validation against the
  published release and coordinate Power BI refresh compatibility with Ramadan.
- **UNVERIFIED:** Linux/Airflow dependency and operator compatibility.
- **UNVERIFIED:** Production secrets, Airflow connections, pools, scheduler,
  executor, alerting, and deployment permissions.
- **UNVERIFIED:** Whether current upstream ingestion exposes the final
  completion signal and partial-run policy required by the downstream gate.

## Exact reusable interfaces

### dbt Core

Use the repository runner from the repository root with a runtime profile and
runtime-injected credentials:

```text
<dbt-python> dbt/run_dbt.py debug --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py parse --profiles-dir <profiles> --target <target> --warn-error --no-use-colors
<dbt-python> dbt/run_dbt.py seed --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py run --profiles-dir <profiles> --target <target> --no-use-colors
<dbt-python> dbt/run_dbt.py test --profiles-dir <profiles> --target <target> --warn-error --no-use-colors
```

Optional supported commands are `source freshness` and `docs generate`.
`dbt/run_dbt.py` propagates exit codes and defaults PostgreSQL JIT off for the
child process. `dbt/run_protected.py` additionally holds the existing
warehouse concurrency manager across seed/run/test and blocks while persisted
Bronze runs remain unfinished; its hard-coded local executable path means it
is not yet an Airflow deployment interface.

### ClickHouse Loader

The existing CLI is:

```text
<loader-python> clickhouse_loader/gold_loader.py --release-id <unique-id> --batch-size 5000
```

Supported flags include `--dry-run`, `--no-publish`, `--release-id`,
`--tables`, and `--batch-size`. Runtime configuration is supplied through
environment variable names already used by the loader (`PG_*`, `POSTGRES_*`,
`CH_*`, `CLICKHOUSE_*`, `PG_GOLD_SCHEMA`, and diagnostic switches); values
must remain secret-managed and must never appear in logs.

The loader reads one PostgreSQL `REPEATABLE READ` read-only snapshot, creates
immutable release-specific ClickHouse tables, validates all selected tables,
and publishes by exchanging one active-release pointer. The existing
`rollback_release` helper exchanges the active pointer with a retained
release; it is not currently exposed as a standalone CLI command.

## Proposed downstream task graph

```text
upstream_bronze_ready
  -> validate_environment_and_run_identity
  -> verify_bronze_persistence_gate
  -> dbt_debug_parse
  -> dbt_seed
  -> dbt_run_silver_and_gold
  -> dbt_test_quality_gate
  -> prepare_and_validate_clickhouse_release
  -> publish_active_release
  -> verify_active_release_pointer
  -> verify_backend_analytical_consumption
  -> downstream_completion
```

This is **PROPOSED**, not implemented. The scheduling owner, DAG schedule,
executor, Airflow version, connections, pools, and upstream trigger mechanism
require coordination with Abdelrahman. A twice-daily lifecycle refresh at
`15 0,12 * * *` is documented as a proposal, not an approved production
schedule.

## Architectural decisions

- **VERIFIED:** Reuse dbt Core and the existing ClickHouse Loader.
- **VERIFIED:** Keep OLTP and OLAP responsibilities separated.
- **VERIFIED:** Preserve the active-release pointer protocol: consumers read
  one published release id and pin it for the whole request or refresh.
- **PROPOSED:** Protect the entire lifecycle—from upstream Bronze writes and
  readiness evaluation through dbt seed/run/test, consistent Gold extraction,
  ClickHouse validation, and atomic publication—with `max_active_runs=1` plus
  target/workflow-level serialization. Task-level pools alone are not
  sufficient; the handoff must coordinate with upstream ingestion so writes do
  not overlap the transformation-to-publication lifecycle.
- **PROPOSED:** Use a stable logical workflow/run identifier across Bronze
  readiness, dbt artifacts, loader release id, and completion evidence.
- **PROPOSED:** Block all downstream publication on any failed gate; preserve
  the last known-good ClickHouse pointer on failure.
- **VERIFIED:** The existing ClickHouse Loader owns source extraction,
  validation, atomic active-release publication, and retained-pointer recovery.
  Airflow must invoke and observe that interface, not create a competing
  release mechanism or unsupported rollback CLI.

## Quality gates and evidence

- **VERIFIED:** Bronze gate must inspect persisted `bronze.collection_runs`,
  statuses, unfinished writes, transaction completion, and partial-run policy;
  process exit code alone is insufficient.
- **VERIFIED:** dbt sequence is seed -> run -> strict test, with non-zero exit
  blocking downstream loading.
- **VERIFIED:** Loader validates schema/types, row counts, key multiplicity,
  referential/content fingerprints, timestamp/number ranges, and JSON NULL vs
  empty-array semantics before publication.
- **VERIFIED:** Existing loader contract tests cover publication-pointer
  exchange, analytical ordering, JSON/Unicode, decimal fingerprints, and
  timestamp normalization.
- **UNVERIFIED:** Current runtime execution of these gates in Airflow.
- **UNVERIFIED:** Current real-data counts; documented synthetic counts are
  evidence snapshots, not permanent runtime requirements.

## Integration requirements and boundaries

- **PROPOSED:** Abdelrahman must provide the authoritative Bronze completion
  signal, collection-run identity/status contract, partial-run policy,
  scheduling ownership, runtime connection names, and Airflow platform choices.
- **PROPOSED:** Ramadan must confirm release-pinned Power BI connection and
  refresh behavior, semantic-model table/view expectations, and validation
  evidence requirements.
- **VERIFIED:** Existing backend API contracts remain unchanged; analytical
  repositories consume ClickHouse only when configured and transactional
  operations remain PostgreSQL-backed.
- **PROPOSED:** The downstream DAG should not mutate source collection state,
  alter migrations, change Data Contract fields, or own frontend/Power BI
  semantic-model code.

## Changed files at this checkpoint

- **VERIFIED:** `AGENTS.md` — new durable repository/workstream instructions.
- **VERIFIED:** `docs/airflow/downstream_status.md` — new Phase 0 status record.
- **VERIFIED:** No production DAG, loader, dbt model, warehouse, backend, or
  shared infrastructure file has been changed.

## Known risks and blockers

- **BLOCKED:** No confirmed Airflow runtime/dependency decision or Linux
  execution environment is present in the approved baseline.
- **BLOCKED:** The authoritative upstream Bronze-ready handoff contract is not
  yet implemented in this worktree.
- **UNVERIFIED:** Runtime dbt dependencies and profile provisioning were not
  revalidated during Phase 0; no dependencies were installed.
- **UNVERIFIED:** Current Power BI live connectivity.
- **UNVERIFIED:** Production-scale performance and timeout values.
- **RISK:** dbt's multi-model run is not one atomic transaction; a failed run
  can leave Silver/Gold models at mixed execution stages, so downstream release
  publication must remain blocked until a clean rebuild and test gate pass.
- **RISK:** Existing docs contain differing test-count snapshots (483 in the
  latest warehouse review versus 461 in the handoff inventory); automated
  acceptance thresholds must use fresh artifacts.
- **RISK:** Canonical opportunity IDs can change across valid releases; the
  loader must replace obsolete analytical rows and consumers must pin releases.

## Next implementation step

**PROPOSED:** Obtain the upstream handoff details from Abdelrahman, then add a
small, independently testable downstream DAG/task module and contract tests on
this branch. Before any write-capable test, provision or select an explicitly
isolated acceptance database and disposable ClickHouse release and document
its sanitized identity and ownership.

## Questions requiring architectural review

1. What is the authoritative Bronze-ready signal: persisted database query,
   Airflow dataset/event, or upstream task dependency, and how is partial
   coverage represented?
2. Which Airflow version, executor, operator set, connection IDs, secret
   backend, pool name, and deployment image are approved?
3. Should `dbt/run_protected.py` be adapted for the Linux/Airflow runtime, or
   should equivalent workflow-level locking be implemented in a dedicated
   operator/task wrapper?
4. What is the approved retry classification and timeout policy for dbt and
   loader stages in the shared runtime?
5. Which isolated PostgreSQL and ClickHouse acceptance environments are owned
   by this workstream and safe for write-capable tests?
6. What exact Power BI gateway/client validation is required before the release
   is considered fully accepted?

## Classification legend

- **VERIFIED:** Supported by inspected code, Git state, latest acceptance
  documentation, or an actually executed read-only check.
- **PROPOSED:** Recommended design awaiting implementation or owner decision.
- **UNVERIFIED:** Not executed or not supported by current runtime evidence.
- **BLOCKED:** Cannot be completed safely until the named prerequisite exists.
