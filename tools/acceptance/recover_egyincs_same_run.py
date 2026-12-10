"""Exact-run Airflow task recovery. --check is read-only; --execute is user-only."""
import argparse,contextlib,datetime,hashlib,io,json,os,subprocess
from pathlib import Path

RUN_ID='manual__full_egress_acceptance_f2395e2d2acd468aa10d68d69d5bc5d7'
CLEAR_IDS={'egyincs.jobs','egyincs.lp_course','gate','prepare_downstream','trigger_downstream'}
TERMINAL={'failed','upstream_failed','skipped'}


def plan_task_ids(states):
    if not CLEAR_IDS.issubset(states) or any(states[x] not in TERMINAL for x in CLEAR_IDS):
        raise ValueError('recovery_tasks_not_terminal')
    if any(states.get(x)!='success' for x in ('wuzzuf.collect','devpost.collect','nti.collect')):
        raise ValueError('successful_tasks_changed')
    return sorted(CLEAR_IDS)


def recover(proof,expected_sha,execute=False):
    from airflow.settings import Session
    from airflow.models.dagrun import DagRun
    from airflow.models.taskinstance import TaskInstance,clear_task_instances
    from airflow.models.dag_version import DagVersion
    from airflow.utils.state import DagRunState
    from sqlalchemy import text
    from downstream_orchestration import verify_runtime_git_provenance
    from matchpoint_ingestion import registry,gate,runner
    assert proof['workflow_run_id']==RUN_ID
    assert os.environ['MATCHPOINT_GIT_SHA']==expected_sha
    verify_runtime_git_provenance(Path('/opt/matchpoint'),expected_sha)
    manifest=json.loads(Path('/opt/matchpoint/runtime-provenance.json').read_text())
    assert manifest['files']==proof['expected_files'],'runtime_compatibility_mismatch'
    assert registry.OPERATIONAL_CONTRACT_VERSION=='matchpoint-operational-v4'
    marker=Path('/opt/airflow/localappdata')/'egyincs-recovery-f2395e2d2acd468aa10d68d69d5bc5d7.json'
    assert marker.parent.is_dir() and os.access(marker.parent,os.W_OK),'recovery_marker_directory_not_writable'
    if marker.exists():
        existing=json.loads(marker.read_text())
        assert existing['run_id']==RUN_ID and existing['runtime_sha']==expected_sha
        return {'recovery':'monitor_existing_only','clear_invoked':False}
    session=Session()
    try:
        if not execute:session.execute(text('SET TRANSACTION READ ONLY'))
        else:
            assert session.execute(text("SELECT pg_try_advisory_xact_lock(hashtext('matchpoint_exact_egyincs_recovery'))")).scalar() is True
        query=session.query(DagRun).filter_by(dag_id='ingestion_sources',run_id=RUN_ID)
        run=(query.with_for_update() if execute else query).one()
        assert run.state=='failed'
        assert session.query(DagRun).filter(DagRun.state.in_(['queued','running'])).count()==0
        assert run.conf=={'sources':['wuzzuf','egyincs','nti','devpost'],'endpoints':['jobs','lp_course'],'load_strategy':'full','allow_bootstrap':False}
        for downstream in session.query(DagRun).filter_by(dag_id='matchpoint_downstream').all():
            assert not isinstance(downstream.conf,dict) or downstream.conf.get('workflow_run_id')!=RUN_ID
        latest=DagVersion.get_latest_version('ingestion_sources',session=session)
        assert str(latest.id)==proof['dag_version_id'] and latest.bundle_version is None
        tasks=session.query(TaskInstance).filter_by(dag_id='ingestion_sources',run_id=RUN_ID).all()
        selected=plan_task_ids({t.task_id:t.state for t in tasks})
        values={}
        for task_id,expected in proof['preserved'].items():
            task=next(t for t in tasks if t.task_id==task_id)
            assert str(task.dag_version_id)==proof['dag_version_id']
            row=session.execute(text("SELECT value FROM xcom WHERE dag_id=:dag AND run_id=:run AND task_id=:task AND key='return_value'"),{'dag':'ingestion_sources','run':RUN_ID,'task':task_id}).one()
            value=json.loads(row[0]) if isinstance(row[0],str) else row[0]
            digest=hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()
            assert digest==expected['xcom_sha256'] and value['run_id']==expected['run_id']
            values[task_id]=value
        query_code=r'''
import json,os,sys,psycopg2
assert os.environ['POSTGRES_HOST']=='mp-downstream-pg-1b984359495b4a0fb968caaff605b79f'
assert os.environ['POSTGRES_DB']=='mp_airflow_v3_1b984359495b'
c=psycopg2.connect(host=os.environ['POSTGRES_HOST'],port=os.environ.get('POSTGRES_PORT','5432'),dbname=os.environ['POSTGRES_DB'],user=os.environ['POSTGRES_USER'],password=os.environ['POSTGRES_PASSWORD'],connect_timeout=10)
try:
 c.set_session(readonly=True,autocommit=False)
 with c.cursor() as q:
  q.execute("SELECT count(*) FROM bronze.collection_runs WHERE status='running'");assert q.fetchone()[0]==0
  out={}
  for task_id,rid in json.loads(sys.argv[1]).items():
   q.execute("SELECT run_id::text,source_name,collection_scope,status,contract_version,hash_version,metadata->>'load_strategy',started_at,finished_at,records_received,records_inserted,records_updated,records_unchanged,records_invalid FROM bronze.collection_runs WHERE run_id=%s",(rid,));row=q.fetchone();assert row
   names=['run_id','source_name','collection_scope','status','contract_version','hash_version','load_strategy','started_at','finished_at','records_received','records_inserted','records_updated','records_unchanged','records_invalid'];d=dict(zip(names,row))
   d['started_at']=d['started_at'].isoformat();d['finished_at']=d['finished_at'].isoformat()
   q.execute('SELECT count(*) FROM bronze.ingestion_observations WHERE collection_run_id=%s',(rid,));d['observed_count']=q.fetchone()[0]
   q.execute('SELECT count(*) FROM bronze.invalid_records WHERE collection_run_id=%s',(rid,));d['rejected_count']=q.fetchone()[0]
   out[task_id]=d
  print(json.dumps(out))
 c.rollback()
finally:c.close()
'''
        child=subprocess.run([runner.resolve_collectors_python(),'-c',query_code,json.dumps({k:v['run_id'] for k,v in values.items()})],env=runner.build_child_environment('database'),capture_output=True,text=True,timeout=30)
        assert child.returncode==0,'preserved_bronze_read_failed'
        persisted=json.loads(child.stdout);now=datetime.datetime.now(datetime.timezone.utc)
        for task_id,value in values.items():
            unit=next(u for u in registry.all_units() if u.full_task_id==task_id);row=persisted[task_id]
            assert gate._validate_persisted_run(unit=unit,result=value,persisted=row,expected_strategy='full') is None
            started=datetime.datetime.fromisoformat(row['started_at']);finished=datetime.datetime.fromisoformat(row['finished_at'])
            assert started<=finished<=now and now-started<=datetime.timedelta(hours=72)
            assert row['records_received']==row['records_inserted']+row['records_updated']+row['records_unchanged']==row['observed_count']==value['accepted']
            assert row['records_invalid']==row['rejected_count']==0
        if not execute:
            session.rollback()
            return {'recovery':'prerequisites_passed','selected_tasks':selected,'preserved_units':3,'clear_invoked':False}
        # Create intent once before the supported Airflow mutation. Uncertain outcomes
        # always require inspection; restarting never automatically clears again.
        descriptor=os.open(marker,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(descriptor,'w') as file:json.dump({'run_id':RUN_ID,'runtime_sha':expected_sha},file)
        clear_task_instances([t for t in tasks if t.task_id in selected],session=session,dag_run_state=DagRunState.QUEUED,run_on_latest_version=False,prevent_running_task=True)
        for task_id,expected in proof['preserved'].items():
            task=next(t for t in tasks if t.task_id==task_id);assert task.state=='success'
            row=session.execute(text("SELECT value FROM xcom WHERE dag_id=:dag AND run_id=:run AND task_id=:task AND key='return_value'"),{'dag':'ingestion_sources','run':RUN_ID,'task':task_id}).one()
            value=json.loads(row[0]) if isinstance(row[0],str) else row[0]
            assert hashlib.sha256(json.dumps(value,sort_keys=True,default=str).encode()).hexdigest()==expected['xcom_sha256']
        session.commit()
        return {'recovery':'queued_existing_run','selected_tasks':selected,'preserved_units':3,'clear_invoked':True}
    except Exception:
        session.rollback();raise
    finally:session.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--expected-runtime-sha',required=True);parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            # Proof is supplied after a JSON separator by the local wrapper.
            proof=json.loads(os.environ['MATCHPOINT_RECOVERY_PROOF'])
            result=recover(proof,args.expected_runtime_sha,args.execute)
    except Exception:
        print(json.dumps({'recovery':'blocked','details':'suppressed','automatic_retrigger':False}));raise SystemExit(1)
    print(json.dumps(result,sort_keys=True))
