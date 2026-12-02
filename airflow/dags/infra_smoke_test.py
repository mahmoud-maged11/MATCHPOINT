"""Infrastructure smoke test for the MATCHPOINT acceptance Airflow stack.

Proves that the scheduler can run a task and reach the isolated warehouse host.
No network calls or database access happen at import time.
"""
from __future__ import annotations

import pendulum
from airflow.sdk import dag, task


@dag(
    dag_id="infra_smoke_test",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="Africa/Cairo"),
    catchup=False,
    max_active_runs=1,
    tags=["infra", "matchpoint"],
)
def infra_smoke_test():
    @task
    def runtime_info() -> dict:
        import os
        import platform
        import sys

        return {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "cairo_time": pendulum.now("Africa/Cairo").to_iso8601_string(),
            "env_id": os.environ.get("MATCHPOINT_ENV_ID", ""),
        }

    @task
    def warehouse_reachable() -> dict:
        import os
        import socket

        host = os.environ["WAREHOUSE_HOST"]
        port = int(os.environ.get("WAREHOUSE_PORT", "5432"))
        with socket.create_connection((host, port), timeout=5):
            pass
        return {"host": host, "port": port, "reachable": True}

    runtime_info() >> warehouse_reachable()


infra_smoke_test()