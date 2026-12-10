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
    $result = Invoke-DockerCommand -Arguments @('exec', '-i', $SchedulerContainer, 'python', '-', $RunId) -StandardInput $probe
    $exitCode = $result.ExitCode
    if ($exitCode -ne 0) { throw "itida_validation_status_probe_failed_exit_$exitCode" }
    try { return ($result.StandardOutput | ConvertFrom-Json) } catch { throw 'itida_validation_status_invalid' }
}

function ConvertTo-WindowsProcessArgument([string]$Argument) {
    if ($Argument.Length -gt 0 -and $Argument -notmatch '[\s"]') { return $Argument }
    $builder = New-Object System.Text.StringBuilder
    [void]$builder.Append([char]34)
    $backslashes = 0
    foreach ($character in $Argument.ToCharArray()) {
        if ($character -eq [char]92) { $backslashes++; continue }
        if ($character -eq [char]34) {
            for ($i = 0; $i -lt (2 * $backslashes + 1); $i++) { [void]$builder.Append([char]92) }
            [void]$builder.Append([char]34)
            $backslashes = 0
            continue
        }
        for ($i = 0; $i -lt $backslashes; $i++) { [void]$builder.Append([char]92) }
        $backslashes = 0
        [void]$builder.Append($character)
    }
    for ($i = 0; $i -lt (2 * $backslashes); $i++) { [void]$builder.Append([char]92) }
    [void]$builder.Append([char]34)
    return $builder.ToString()
}

function Invoke-DockerCommand {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [AllowNull()][string]$StandardInput
    )
    $dockerPath = (Get-Command docker.exe -ErrorAction Stop).Source
    $startInfo = New-Object System.Diagnostics.ProcessStartInfo
    $startInfo.FileName = $dockerPath
    $startInfo.Arguments = (($Arguments | ForEach-Object { ConvertTo-WindowsProcessArgument $_ }) -join ' ')
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $hasInput = $PSBoundParameters.ContainsKey('StandardInput') -and $null -ne $StandardInput
    $startInfo.RedirectStandardInput = $hasInput

    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $startInfo
    if (-not $process.Start()) { throw 'docker_process_start_failed' }
    $stdoutTask = $process.StandardOutput.ReadToEndAsync()
    $stderrTask = $process.StandardError.ReadToEndAsync()
    if ($hasInput) {
        $process.StandardInput.Write($StandardInput)
        $process.StandardInput.Close()
    }
    $process.WaitForExit()
    $exitCode = $process.ExitCode
    $stdout = $stdoutTask.GetAwaiter().GetResult()
    $stderr = $stderrTask.GetAwaiter().GetResult()
    $process.Dispose()
    return [pscustomobject]@{ ExitCode = $exitCode; StandardOutput = $stdout; StandardError = $stderr }
}

function Get-SanitizedExceptionType([string]$StandardError) {
    $allowed = @('AirflowException','DagNotFound','DagRunAlreadyExists','OperationalError','InterfaceError',
        'DBAPIError','SQLAlchemyError','TimeoutError','ConnectionError','PermissionError','FileNotFoundError',
        'ValueError','TypeError','RuntimeError','SystemExit','OSError','Exception')
    $matches = [regex]::Matches($StandardError, '(?m)^\s*([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception))(?::|$)')
    if ($matches.Count -eq 0) { return 'unknown' }
    $name = ($matches[$matches.Count - 1].Groups[1].Value -split '\.')[-1]
    if ($allowed -contains $name) { return $name }
    return 'other'
}

$containerCheck = Invoke-DockerCommand -Arguments @('inspect', '--type', 'container', '--format', '{{.State.Running}}', $SchedulerContainer)
$containerExitCode = $containerCheck.ExitCode
if ($containerExitCode -ne 0 -or $containerCheck.StandardOutput.Trim() -ne 'true') { throw 'existing_airflow_scheduler_not_running' }
$collectorCheck = Invoke-DockerCommand -Arguments @('exec', $SchedulerContainer, '/opt/collectors-venv/bin/python', '-c', $collectorRuntimeProbe)
$collectorExitCode = $collectorCheck.ExitCode
if ($collectorExitCode -ne 0 -or $collectorCheck.StandardOutput -notmatch '"updated_itida_collector": true') {
    throw 'itida_validation_collector_image_not_updated'
}
$airflowCheck = Invoke-DockerCommand -Arguments @('exec', $SchedulerContainer, 'python', '-c', $airflowRuntimeProbe)
$airflowExitCode = $airflowCheck.ExitCode
if ($airflowExitCode -ne 0 -or $airflowCheck.StandardOutput -notmatch '"updated_airflow_diagnostics": true') {
    throw 'itida_validation_runtime_image_not_updated'
}

if (-not (Test-Path -LiteralPath $checkpointDirectory -PathType Container)) {
    New-Item -ItemType Directory -Path $checkpointDirectory -Force | Out-Null
}
$checkpointExists = Test-Path -LiteralPath $checkpoint -PathType Leaf
if ($checkpointExists) {
    if ([IO.File]::ReadAllText($checkpoint).Trim() -ne $runId) { throw 'itida_checkpoint_identity_invalid' }
}
$existing = Get-RunState $runId
if (-not $checkpointExists) {
    $stream = [IO.File]::Open($checkpoint, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($runId)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
}
if ($existing.state -eq 'not_found') {
    $conf = @{ sources = @('itida'); endpoints = @(); load_strategy = 'full'; allow_bootstrap = $false } |
        ConvertTo-Json -Compress -Depth 5
    $trigger = Invoke-DockerCommand -Arguments @('exec', $SchedulerContainer, 'airflow', 'dags', 'trigger',
        'ingestion_sources', '--run-id', $runId, '--conf', $conf)
    $triggerExitCode = $trigger.ExitCode
    $afterTrigger = Get-RunState $runId
    if ($afterTrigger.state -eq 'not_found' -and $triggerExitCode -ne 0) {
        $exceptionType = Get-SanitizedExceptionType $trigger.StandardError
        throw "itida_trigger_failed_exit_${triggerExitCode}_$exceptionType`_checkpoint_preserved"
    }
    if ($afterTrigger.state -eq 'not_found') {
        for ($attempt = 0; $attempt -lt 5 -and $afterTrigger.state -eq 'not_found'; $attempt++) {
            Start-Sleep -Seconds 2
            $afterTrigger = Get-RunState $runId
        }
    }
    if ($afterTrigger.state -eq 'not_found') { throw 'itida_trigger_not_visible_checkpoint_preserved_no_retrigger' }
    if ($triggerExitCode -eq 0) {
        Write-Output 'EXECUTION=TRIGGERED_ITIDA_ONLY'
    } else {
        Write-Output 'EXECUTION=EXISTING_RUN_MONITORING_ONLY'
    }
} else {
    Write-Output 'EXECUTION=EXISTING_RUN_MONITORING_ONLY'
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
