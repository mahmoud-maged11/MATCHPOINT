"""Read-only, sanitized checks for the existing disposable live acceptance runtime."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path

OPERATION = "1b984359495b4a0fb968caaff605b79f"
STATES = {"queued", "running", "success", "failed", "upstream_failed", "skipped", "scheduled", "deferred", "up_for_retry", "up_for_reschedule", "removed", "restarting"}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "preflight"
    assert mode in {"preflight", "start", "status"}
    assert os.environ["POSTGRES_HOST"] == f"mp-downstream-pg-{OPERATION}"
    assert os.environ["POSTGRES_DB"] == "mp_airflow_v3_1b984359495b"
    assert os.environ["CH_HOST"] == f"mp-downstream-ch-{OPERATION}"
    assert os.environ["CH_DATABASE"] == "mp_airflow_v3_4a0fb968caaf"
    assert os.environ.get("MATCHPOINT_INGESTION_MANUAL_ONLY") == "true"
    sys.path.insert(0, "/opt/airflow/dags")
    from airflow.settings import Session
    from airflow.models.dagrun import DagRun
    from airflow.models.dag import DagModel
    from airflow.models.pool import Pool
    from airflow.models.taskinstance import TaskInstance
    from sqlalchemy import text
    from matchpoint_ingestion.runner import build_child_environment, resolve_collectors_python

    result = {"mode": mode}
    session = Session()
    try:
        if mode in {"preflight", "start"}:
            assert session.query(DagRun).filter(DagRun.state.in_(["queued", "running"])).count() == 0
            dags = session.query(DagModel).filter(DagModel.dag_id.in_(["ingestion_sources", "matchpoint_downstream"])).all()
            assert len(dags) == 2 and all(not d.is_paused for d in dags)
            assert session.query(Pool).filter(Pool.pool == "mp_collectors").one().slots == 2
            assert session.execute(text("SELECT count(*) FROM import_error")).scalar() == 0
            if mode == "preflight":
                from downstream_orchestration import verify_runtime_git_provenance
                verify_runtime_git_provenance(Path("/opt/matchpoint"), os.environ["MATCHPOINT_GIT_SHA"])
                import ingestion_sources
                import matchpoint_downstream
                assert ingestion_sources.dag.schedule is None
                assert matchpoint_downstream.matchpoint_downstream.schedule is None
            assert any(line.split()[1] == "00000000" for line in Path("/proc/net/route").read_text().splitlines()[1:])
            result.update(active_dag_runs=0, import_errors=0, collector_pool_slots=2,
                          manual_only=True, provenance_evidence="verified" if mode == "preflight" else "reused_preflight", default_route=True, dags_ready=True)
        else:
            run_id = sys.argv[2]
            assert re.fullmatch(r"manual__full_egress_acceptance_[0-9a-f]{32}", run_id)
            upstream = session.query(DagRun).filter_by(dag_id="ingestion_sources", run_id=run_id).one_or_none()
            result["upstream_state"] = upstream.state if upstream and upstream.state in STATES else "not_found"
            downstream = []
            if upstream:
                # Only downstream runs created since this acceptance run; no XCom mutation.
                candidates = session.query(DagRun).filter(DagRun.dag_id == "matchpoint_downstream", DagRun.run_after >= upstream.run_after).all()
                downstream = [run for run in candidates if isinstance(run.conf, dict)
                              and run.conf.get("workflow_run_id") == run_id
                              and run.conf.get("source_dag_id") == "ingestion_sources"]
            result["downstream_states"] = [r.state if r.state in STATES else "unknown" for r in downstream]
            runs = ([upstream] if upstream else []) + downstream
            result["tasks"] = []
            for run in runs:
                for task in session.query(TaskInstance).filter_by(dag_id=run.dag_id, run_id=run.run_id).all():
                    result["tasks"].append({"dag": run.dag_id, "task": task.task_id if re.fullmatch(r"[a-z_.]+", task.task_id) else "unknown",
                                            "state": task.state if task.state in STATES else "pending"})
    finally:
        session.rollback()
        session.close()

    # Use the collector interpreter and its exact restricted database environment.
    query = r'''
import os,json,psycopg2
try:
 c=psycopg2.connect(host=os.environ['POSTGRES_HOST'],port=os.environ.get('POSTGRES_PORT','5432'),dbname=os.environ['POSTGRES_DB'],user=os.environ['POSTGRES_USER'],password=os.environ['POSTGRES_PASSWORD'],connect_timeout=10)
 c.set_session(readonly=True)
 with c.cursor() as q:
  q.execute("SELECT count(*) FROM bronze.collection_runs WHERE status='running'")
  active=q.fetchone()[0]
  q.execute('SELECT count(*) FROM bronze.source_listings')
  listings=q.fetchone()[0]
  q.execute('SELECT count(*) FROM bronze.collection_runs')
  runs=q.fetchone()[0]
 c.rollback();c.close()
 print(json.dumps(dict(active_bronze_runs=active,bronze_listings=listings,bronze_runs=runs)))
except Exception:
 print(json.dumps(dict(error='bronze_read_failed')))
 raise SystemExit(1)
'''
    child = subprocess.run([resolve_collectors_python(), "-c", query], env=build_child_environment("database"), capture_output=True, text=True, timeout=30)
    assert child.returncode == 0
    bronze = json.loads(child.stdout)
    assert set(bronze) == {"active_bronze_runs", "bronze_listings", "bronze_runs"}
    assert all(type(v) is int and v >= 0 for v in bronze.values())
    if mode in {"preflight", "start"}:
        assert bronze["active_bronze_runs"] == 0
    result.update(bronze)
    return result


if __name__ == "__main__":
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            report = main()
        print(json.dumps(report, sort_keys=True))
    except Exception as error:
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        local_lines = [frame.lineno for frame in frames if frame.filename in {__file__, "<stdin>"}]
        print(json.dumps({"probe": "failed", "details": "suppressed", "probe_lines": local_lines,
                          "error_type": type(error).__name__ if type(error).__name__ in {"AssertionError", "AttributeError", "ImportError", "ModuleNotFoundError", "KeyError", "TimeoutExpired"} else "other"}))
        raise SystemExit(1)
