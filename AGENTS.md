# MATCHPOINT Agent Instructions

## Scope and architecture

MATCHPOINT uses the following data path:

```text
Python collection -> PostgreSQL Bronze -> dbt Core Silver -> dbt Core Gold
  -> ClickHouse release-pinned analytical serving -> ASP.NET Core / Power BI
```

The application OLTP database and analytical OLAP warehouse are separate.
Preserve that boundary and the existing Data Contract v3.0.0 and public API
contracts.

The downstream Airflow workstream owns:

- Bronze readiness verification after the upstream persistence handoff.
- dbt Silver/Gold orchestration and warehouse quality gates.
- Existing ClickHouse Loader orchestration, release validation, publication,
  recovery, and backend analytical-consumption checks.
- Idempotency, concurrency protection, failure handling, rollback coordination,
  operational evidence, and final end-to-end integration.

Reuse the implemented dbt Core project and `clickhouse_loader/gold_loader.py`.
Do not introduce Spark, a competing transformation framework, a competing
release manager, or a second analytical loading path.

## Integration boundaries

Coordinate upstream handoff details with Abdelrahman, who owns Airflow
infrastructure/runtime, scheduler/executor, source collection orchestration,
Bronze ingestion, upstream quality checks, and the Bronze completion signal.
Do not duplicate those responsibilities in downstream DAG code.

Coordinate analytical semantic-model and refresh compatibility with Ramadan.
Power BI must consume only a validated, published, release-pinned ClickHouse
release. Power BI live connectivity remains unverified until exercised in an
authorized gateway/client environment.

Do not change the Data Contract or public API contracts silently. Backend
changes are allowed only for a demonstrated analytical integration defect and
must preserve the existing OLTP/OLAP separation.

## Safety and security

- Never write to the original warehouse or overwrite an active analytical
  release.
- Use isolated acceptance databases and disposable ClickHouse releases for
  write-capable validation. Verify ownership, identity, and isolation first.
- Never restore backups over the original database, run destructive shared
  Docker commands, or use `docker compose down -v` against shared services.
- Never commit credentials, passwords, tokens, API keys, environment files,
  sensitive Docker labels, raw environment values, connection strings with
  secrets, backups, extracted datasets, personal information, or runtime logs.
- Sanitize command output before displaying, logging, or documenting it.
  Prefer allowlisted metadata over raw Docker inspection or configuration
  dumps; redact values without changing the underlying configuration.

## Git and collaboration workflow

Work only in the isolated `feature/airflow-transform-publish` worktree for
this downstream implementation. Preserve teammate work and inspect incoming
history before basing changes on it. Do not reset destructively, force-push,
merge unrelated or unapproved branches, or push to `main` or
`feature/backend-integration`.

At meaningful checkpoints, prepare a narrowly scoped commit containing the
implementation and updated downstream status. Before any push, fetch origin,
inspect incoming changes, verify branch identity and ancestry, review the
staged inventory, scan for secrets, and obtain explicit project-owner approval.
Do not push during Phase 0 without that approval.

Proactively implement useful improvements within this assigned workstream,
while preserving validated behavior and compatibility. Avoid redundant scans,
builds, dependency installation, and acceptance runs. Never claim acceptance
without recorded execution evidence.

`docs/pending_tasks.md` may be stale. Treat actual code, Git history, latest
acceptance reports, and executed evidence as authoritative. Reconcile that
document only when the downstream implementation phase explicitly includes
the documentation update; do not infer completion from unchecked entries.

## Validation expectations

Use the standard dbt runner at `dbt/run_dbt.py` with the dedicated dbt runtime
and runtime-injected secrets. Use the existing loader CLI and its validation
and publication gates. Archive sanitized dbt and loader evidence per stage.

Every downstream publication path must preserve:

- Bronze readiness and run-identity checks.
- dbt seed, run, and strict test ordering.
- Workflow-level serialization and duplicate-trigger protection.
- Repeatable-read Gold extraction and all-table parity/fingerprint checks.
- Atomic active-release pointer publication and last-known-good protection.
- Release-pinned backend and Power BI consumer behavior.

Classify findings and acceptance evidence as `VERIFIED`, `PROPOSED`,
`UNVERIFIED`, or `BLOCKED`.
