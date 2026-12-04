"""MATCHPOINT: close orphaned runs (status 'running' whose collector process is dead).

Manual only. Dry run by default. Safety: a run is touched only if (1) it is older than min_age_minutes, (2) it has
no snapshot (otherwise use ingestion_recover), and (3) its per-run recovery advisory lock can be taken, which
proves no live collector owns it. The run is then finalized as 'aborted' through the collector's own finish_run.
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.sdk import DAG, Param, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

from matchpoint_ingestion import registry, runner

with DAG(
    dag_id="ingestion_abandon_orphans",
    description="Close runs left 'running' by a dead collector (dry run by default).",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=30),
    tags=["matchpoint", "ingestion", "recovery"],
    default_args={"owner": "data-engineering"},
    params={
        "min_age_minutes": Param(registry.DEFAULT_ABANDON_AGE_MINUTES, type="integer", minimum=0,
                                 description="Only runs started at least this long ago are considered. The default is above the "
                                             "longest source timeout; lower values are for acceptance tests only."),
        "dry_run": Param(True, type="boolean", description="Report only; change nothing."),
    },
) as dag:

    @task(retries=0, pool=registry.POOL, execution_timeout=timedelta(minutes=10))
    def abandon() -> dict:
        p = get_current_context()["params"]
        try:
            return runner.abandon_orphans(p["min_age_minutes"], p["dry_run"])
        except (runner.CollectorFailure, ValueError) as exc:
            raise AirflowFailException(str(exc))

    abandon()
