"""MATCHPOINT ingestion: run the active collectors into Bronze, then gate on a clean state.

- Daily scheduled collection at 02:00 UTC using the recurring source policy.
- One TaskGroup per source, generated from the registry (no per-source code). egyincs has one task per endpoint.
- Collector tasks never auto-retry a run: only a busy source lock is retryable (see matchpoint_ingestion.runner).
- The final gate fails unless every selected source completed AND no run is left in 'running'.
  `ready_for_dbt` is true only for a full or recurring run that completed all 6 active sources (7 units); bounded or partial-coverage
  runs return a payload with `ready_for_dbt: false` and the reasons. Only an eligible handoff triggers the downstream DAG.
- An egyincs endpoint without a checkpoint is never bootstrapped (full history load) unless allow_bootstrap=true.
- Default strategy is recurring; bounded acceptance remains explicitly selectable.
"""
from __future__ import annotations
import os as _schedule_os

import os
import hashlib
from datetime import timedelta

import pendulum
from airflow.sdk import DAG, Param, TaskGroup, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException, AirflowSkipException
from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator

from matchpoint_ingestion import existing_run, gate as gate_logic, registry, runner

from pathlib import Path
from downstream_orchestration import (
    ConfigurationError,
    verify_runtime_git_provenance,
)


def verify_ingestion_provenance() -> str:
    repo_root = Path(
        os.environ.get(
            "MATCHPOINT_REPO_ROOT",
            str(Path(__file__).resolve().parents[2]),
        )
    )

    try:
        return verify_runtime_git_provenance(
            repo_root,
            os.environ.get("MATCHPOINT_GIT_SHA", ""),
        )
    except ConfigurationError:
        raise AirflowFailException(
            "Ingestion runtime provenance verification failed"
        ) from None


SOURCE_IDS = list(registry.SOURCES)

with DAG(
    dag_id="ingestion_sources",
    description="Collect all sources into Bronze with bounded or full loads, then gate.",
    schedule=None if _schedule_os.environ.get(
        "MATCHPOINT_INGESTION_MANUAL_ONLY", "false"
    ).lower() == "true" else "0 2 * * *",
    render_template_as_native_obj=True,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=14),
    tags=["matchpoint", "ingestion"],
    default_args={"owner": "data-engineering"},
    params={
        "sources": Param(SOURCE_IDS, type="array", items={"type": "string", "enum": SOURCE_IDS},
                         description="Sources to collect in this run."),
        "load_strategy": Param("recurring", type="string", enum=["bounded", "recurring", "full"],
                               description="bounded = small test limits; recurring = per-source policy "
                                           "(egyincs incremental, others full); full = unbounded full load."),
        "endpoints": Param(["jobs", "lp_course"], type="array",
                           items={"type": "string", "enum": ["jobs", "lp_course"]},
                           description="egyincs endpoints to collect (ignored for other sources). Note: "
                                       "'recurring' on an endpoint with no checkpoint runs --bootstrap = a FULL history load."),
        "max_jobs": Param(5, type="integer", minimum=1, maximum=200),
        "max_pages": Param(1, type="integer", minimum=1, maximum=20),
        "allow_bootstrap": Param(False, type="boolean",
                                description="Approve --bootstrap (FULL history load) for an egyincs endpoint that has no "
                                            "checkpoint. Off by default; a missing checkpoint then fails the task."),
    },
) as dag:

    @task(retries=2, retry_delay=timedelta(minutes=2), pool=registry.POOL)
    def collect(source_id: str, endpoint: str | None = None) -> dict:
        ctx = get_current_context()
        p = ctx["params"]
        if source_id not in p["sources"]:
            raise AirflowSkipException(f"{source_id} not selected for this run")
        if endpoint is not None and endpoint not in p["endpoints"]:
            raise AirflowSkipException(f"{source_id}.{endpoint} not selected for this run")
        verify_ingestion_provenance()
        src = registry.SOURCES[source_id]
        strategy = p["load_strategy"]
        if strategy == "recurring":
            strategy = src.recurring_strategy
        try:
            binding = os.environ.get("MATCHPOINT_EXISTING_JOBS_RUN")
            if binding is not None and (source_id, endpoint) == ("egyincs", "jobs"):
                return existing_run.recover(
                    binding, workflow_run_id=ctx["dag_run"].run_id, strategy=strategy,
                )
            return runner.collect(
                source_id, src.mode, endpoint, strategy, p["max_jobs"], p["max_pages"],
                registry.BOUNDED_TIMEOUT_MINUTES, src.full_timeout_minutes,
                allow_bootstrap=bool(p.get("allow_bootstrap", False)),
            )
        except runner.CollectorRetryable as exc:
            raise RuntimeError(str(exc))          # ordinary exception -> Airflow retries
        except runner.CollectorFailure as exc:
            raise AirflowFailException(str(exc))  # final: never re-collect automatically

    @task(trigger_rule="all_done")
    def gate() -> dict:
        ctx = get_current_context()
        ti, p, dag_run = ctx["ti"], ctx["params"], ctx["dag_run"]
        selected = gate_logic.selected_units(p)
        results = {u.key: ti.xcom_pull(task_ids=u.full_task_id) for u in selected}
        persisted_runs = {}
        for unit in selected:
            result = results.get(unit.key)
            run_id = result.get("run_id") if isinstance(result, dict) else None
            if not isinstance(run_id, str):
                persisted_runs[unit.key] = None
                continue
            try:
                persisted_runs[unit.key] = runner.run_details(run_id)
            except Exception:
                persisted_runs[unit.key] = None
        still_running = runner.running_runs()
        try:
            return gate_logic.build_gate_result(
                params=p, results=results, persisted_runs=persisted_runs, still_running=still_running,
                workflow_run_id=dag_run.run_id,
                logical_date=getattr(dag_run, "logical_date", None) or getattr(dag_run, "run_after", None),
                git_sha=verify_ingestion_provenance(),
            )
        except gate_logic.GateClosed as exc:
            raise AirflowFailException(str(exc))

    collectors = []
    for source in registry.SOURCES.values():
        with TaskGroup(group_id=source.id):
            for unit in source.units():
                t = collect.override(
                    task_id=unit.task_id,
                    execution_timeout=timedelta(minutes=source.full_timeout_minutes),
                )(source.id, unit.endpoint)
                collectors.append(t)
    @task
    def prepare_downstream(handoff: dict) -> dict:
        if (
            handoff.get("ready_for_dbt") is not True
            or handoff.get("trigger_enabled") is not True
            or handoff.get("all_sources_complete") is not True
            or handoff.get("load_strategy") not in ("full", "recurring")
            or handoff.get("allow_partial") is not False
            or handoff.get("historical_recovery_policy") is not None
        ):
            raise AirflowSkipException("No eligible operational handoff")

        ids = sorted(handoff["bronze_run_ids"])
        digest = hashlib.sha256("|".join(ids).encode()).hexdigest()
        return {"run_id": "operational__" + digest, "conf": handoff}

    handoff = gate()
    collectors >> handoff
    prepared = prepare_downstream(handoff)

    trigger = TriggerDagRunOperator(
        task_id="trigger_downstream",
        trigger_dag_id=registry.DOWNSTREAM_DAG_ID,
        trigger_run_id="{{ ti.xcom_pull(task_ids='prepare_downstream')['run_id'] }}",
        conf="{{ ti.xcom_pull(task_ids='prepare_downstream')['conf'] }}",
        reset_dag_run=False,
        skip_when_already_exists=True,
        wait_for_completion=False,
        fail_when_dag_is_paused=True,
        openlineage_inject_parent_info=False,
        retries=0,
    )
    prepared >> trigger
