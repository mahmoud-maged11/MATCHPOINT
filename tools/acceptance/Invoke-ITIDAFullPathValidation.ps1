# User-run validation only. Triggers the ITIDA unit alone; the unchanged gate
# must block publication because the other operational units are not selected.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-f0-9]{32}$')]
    [string]$OperationId,
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}$')]
    [string]$SchedulerContainer = 'mpacc-af-1b984359495b4a0fb968caaff605b79f-airflow-scheduler-1'
)

$ErrorActionPreference = 'Stop'
$runId = "manual__itida_full_path_$OperationId"
$checkpointDirectory = Join-Path $env:LOCALAPPDATA "MATCHPOINT\acceptance\itida-fullpath-$OperationId"
$checkpoint = Join-Path $checkpointDirectory 'airflow-run-id.txt'
$probe = @'
import json,re,sys
from airflow.settings import Session
from airflow.models.dagrun import DagRun
from airflow.models.taskinstance import TaskInstance
rid=sys.argv[1]
assert re.fullmatch(r'manual__itida_full_path_[a-f0-9]{32}',rid)
allowed={'queued','running','success','failed','upstream_failed','skipped','scheduled','deferred','up_for_retry','up_for_reschedule','removed','restarting'}
s=Session()
try:
 d=s.query(DagRun).filter_by(dag_id='ingestion_sources',run_id=rid).one_or_none()
 if d is None: out={'run_id':rid,'state':'not_found','tasks':[]}
 else:
  tasks=[]
  for t in s.query(TaskInstance).filter_by(dag_id=d.dag_id,run_id=d.run_id).all():
   tasks.append({'task':t.task_id if re.fullmatch(r'[a-z_.]+',t.task_id) else 'unknown','state':t.state if t.state in allowed else 'unknown'})
  out={'run_id':rid,'state':d.state if d.state in allowed else 'unknown','tasks':tasks}
 print(json.dumps(out,sort_keys=True))
finally:
 s.rollback();s.close()
'@
$collectorRuntimeProbe = @'
import inspect,json
from scrapers.sources.itida import ITIDAScraper
from scrapers.storage.rejection_policy import valid_egyincs_rejection_evidence
source=inspect.getsource(ITIDAScraper.scrape)
assert '_collected_results' in source and callable(valid_egyincs_rejection_evidence)
assert inspect.getfile(ITIDAScraper).startswith('/opt/matchpoint/')
print(json.dumps({'updated_itida_collector':True}))
'@
$airflowRuntimeProbe = @'
import inspect,json
from matchpoint_ingestion.runner import _safe_itida_failure_event
assert callable(_safe_itida_failure_event)
assert inspect.getfile(_safe_itida_failure_event).startswith('/opt/airflow/dags/')
print(json.dumps({'updated_airflow_diagnostics':True}))
'@

function Get-RunState([string]$RunId) {
    $raw = $probe | & docker exec -i $SchedulerContainer python - $RunId 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'itida_validation_status_probe_failed' }
    try { return ($raw | ConvertFrom-Json) } catch { throw 'itida_validation_status_invalid' }
}

$exists = & docker inspect --type container --format '{{.State.Running}}' $SchedulerContainer 2>$null
if ($LASTEXITCODE -ne 0 -or $exists -ne 'true') { throw 'existing_airflow_scheduler_not_running' }
$collectorStatus = & docker exec $SchedulerContainer /opt/collectors-venv/bin/python -c $collectorRuntimeProbe 2>$null
if ($LASTEXITCODE -ne 0 -or [string]$collectorStatus -notmatch '"updated_itida_collector": true') {
    throw 'itida_validation_collector_image_not_updated'
}
$airflowStatus = & docker exec $SchedulerContainer python -c $airflowRuntimeProbe 2>$null
if ($LASTEXITCODE -ne 0 -or [string]$airflowStatus -notmatch '"updated_airflow_diagnostics": true') {
    throw 'itida_validation_runtime_image_not_updated'
}

if (-not (Test-Path -LiteralPath $checkpointDirectory -PathType Container)) {
    New-Item -ItemType Directory -Path $checkpointDirectory -Force | Out-Null
}
if (Test-Path -LiteralPath $checkpoint -PathType Leaf) {
    if ([IO.File]::ReadAllText($checkpoint).Trim() -ne $runId) { throw 'itida_checkpoint_identity_invalid' }
    Write-Output 'EXECUTION=RESUME_MONITORING_ONLY'
} else {
    $existing = Get-RunState $runId
    $stream = [IO.File]::Open($checkpoint, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($runId)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
    if ($existing.state -eq 'not_found') {
        $conf = @{ sources = @('itida'); endpoints = @(); load_strategy = 'full'; allow_bootstrap = $false } |
            ConvertTo-Json -Compress -Depth 5
        $null = & docker exec $SchedulerContainer airflow dags trigger ingestion_sources `
            --run-id $runId --conf $conf 2>$null
        if ($LASTEXITCODE -ne 0) { throw 'itida_trigger_unconfirmed_checkpoint_prevents_retrigger' }
        Write-Output 'EXECUTION=TRIGGERED_ITIDA_ONLY'
    } else {
        Write-Output 'EXECUTION=EXISTING_RUN_MONITORING_ONLY'
    }
}

Write-Output "ITIDA_ACCEPTANCE_RUN_ID=$runId"
$deadline = [DateTime]::UtcNow.AddHours(8)
$last = ''
do {
    $state = Get-RunState $runId
    $compact = $state | ConvertTo-Json -Compress -Depth 5
    if ($compact -ne $last) { Write-Output $compact; $last = $compact }
    if ($state.state -eq 'not_found') { throw 'checkpoint_run_missing_no_retrigger' }
    if ($state.state -in @('success','failed')) {
        Write-Output 'VALIDATION_COMPLETE=INSPECT_TASK_ITIDA_COLLECT_AND_INGESTION_GATE'
        Write-Output 'DIAGNOSTIC_EVIDENCE=Airflow task log contains only allowlisted stage and exception type'
        break
    }
    Start-Sleep -Seconds 20
} while ([DateTime]::UtcNow -lt $deadline)

if ($state.state -notin @('success','failed')) { throw 'itida_validation_monitor_timeout_checkpoint_preserved' }
