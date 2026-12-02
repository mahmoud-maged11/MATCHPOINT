"""MATCHPOINT ingestion recovery: resume PERSISTENCE of an interrupted run from its encrypted snapshot.

Manual only. This never re-collects from the source: it calls `scrapers.main --recover-run-id <uuid>`.
Needs the snapshot (volume af_snapshots, same SNAPSHOT_ENCRYPTION_KEY and database identity as the original
run). Without a snapshot only an already-completed run can be confirmed; a run that died while collecting has
no snapshot and cannot be recovered this way.
A recovered partial/failed/aborted run is finalized as such: the result says needs_new_collection=true.
"""
from __future__ import annotations

from datetime import timedelta

import pendulum
from airflow.sdk import DAG, Param, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

from matchpoint_ingestion import registry, runner

with DAG(
    dag_id="ingestion_recover",
    description="Resume persistence of one run from its snapshot (never re-collects).",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(hours=2),
    tags=["matchpoint", "ingestion", "recovery"],
    default_args={"owner": "data-engineering"},
    params={"run_id": Param(type="string", minLength=36, maxLength=36,
                            description="UUID of the collection run to recover.")},
) as dag:

    @task(retries=0, pool=registry.POOL, execution_timeout=timedelta(minutes=90))
    def recover() -> dict:
        run_id = get_current_context()["params"]["run_id"].strip()
        try:
            return runner.recover(run_id)
        except (runner.CollectorFailure, ValueError) as exc:
            raise AirflowFailException(str(exc))

    recover()
