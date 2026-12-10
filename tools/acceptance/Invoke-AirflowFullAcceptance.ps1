# Run locally by the user only. Windows PowerShell 5.1.
# Triggers one full five-unit Airflow run; the existing gate controls downstream.
# A checkpoint prevents duplicate triggers when this script is restarted.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-f0-9]{32}$')]
    [string]$OperationId
)
$ErrorActionPreference = 'Stop'
$scheduler = 'mpacc-af-1b984359495b4a0fb968caaff605b79f-airflow-scheduler-1'
$privateDirectory = Join-Path $env:LOCALAPPDATA 'MATCHPOINT\acceptance\fresh-1b984359495b4a0fb968caaff605b79f'
$checkpoint = Join-Path $privateDirectory "full-egress-$OperationId-run-id.txt"
$probe = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'probe_live_airflow.py')
$runId = "manual__full_egress_acceptance_$OperationId"
$status = $null
$serving = $null
$summaryPath = Join-Path $privateDirectory "full-egress-$OperationId-summary.json"

function Write-Summary([string]$Outcome) {
    $allPassed = $Outcome -eq 'AIRFLOW_AND_SERVING_SUCCESS'
    $rows = @()
    foreach ($phase in @('WS04-P00','WS04-P01','WS04-P02','WS05-P00','WS05-P01','WS05-P02')) {
        $live = 'PENDING_USER_EXECUTION_OR_FAILED_RUN_REVIEW'
        if ($allPassed) { $live = 'PASSED_CURRENT_RUN' }
        if ($phase -eq 'WS04-P00') { $live = 'PASSED_RUNTIME_PREFLIGHT' }
        if ($phase -eq 'WS04-P02') { $live = 'PENDING_RECOVERY_SCENARIOS' }
        $rows += [pscustomobject][ordered]@{
            PHASE = $phase
            IMPLEMENTATION_STATUS = $(if ($phase -eq 'WS05-P02') { 'IN_PROGRESS' } else { 'COMPLETE_SCOPED_PENDING_FINAL_REVIEW' })
            STATIC_VALIDATION_STATUS = 'PASSED_SCOPED_SCRIPTS'
            UNIT_TEST_STATUS = $(if ($phase -eq 'WS05-P01') { 'PASSED_NEW_SERVING_PROBE_4_CASES_AND_REUSED_HISTORICAL' } elseif ($phase -in @('WS04-P02','WS05-P02')) { 'PASSED_4_MOCKED_SCRIPT_SCENARIOS_AND_REUSED_HISTORICAL' } else { 'REUSED_HISTORICAL_COMPONENT_EVIDENCE' })
            INTEGRATION_TEST_STATUS = $(if ($phase -eq 'WS04-P02') { 'PENDING_RECOVERY_SCENARIOS' } elseif ($phase -eq 'WS04-P00') { 'PASSED_ISOLATED_NETWORK_AND_RUNTIME' } elseif ($allPassed) { 'PASSED_CURRENT_PIPELINE' } else { 'PENDING_CURRENT_PIPELINE' })
            RUNTIME_VALIDATION_STATUS = $(if ($phase -eq 'WS04-P00') { 'PASSED_PREFLIGHT' } elseif ($allPassed) { 'PASSED_CURRENT_PIPELINE' } else { 'PREFLIGHT_ONLY' })
            LIVE_EXECUTION_STATUS = $live
            OPERATIONAL_ACCEPTANCE_STATUS = 'PENDING_EVIDENCE_AND_PHASE_REVIEW'
            GIT_DELIVERY_STATUS = 'UNCOMMITTED_PR45_OPEN_NOT_MERGED'
        }
    }
    $summary = [pscustomobject][ordered]@{
        outcome = $Outcome; run_id = $runId; observed_utc = [DateTime]::UtcNow.ToString('o')
        pipeline = $status; serving = $serving; section_21 = $rows
        limitations = @('Production diagnostic image removal and final PR review remain pending.',
            'Recovery scenarios and independent backend KPI parity require evidence review; DAG success alone is not final acceptance.')
    }
    $json = $summary | ConvertTo-Json -Depth 15
    [IO.File]::WriteAllText($summaryPath, $json, (New-Object Text.UTF8Encoding($false)))
    Write-Output $json
    Write-Output "SANITIZED_SUMMARY=$summaryPath"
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


function Invoke-Probe([string]$Mode, [string]$RunId) {
    $arguments = @('exec', '-i', $scheduler, 'python', '-', $Mode)
    if ($Mode -eq 'status') { $arguments += $RunId }
    $result = Invoke-DockerCommand -Arguments $arguments -StandardInput $probe
    $exitCode = $result.ExitCode
    if ($exitCode -ne 0) { throw 'readiness_or_status_probe_failed' }
    $raw = $result.StandardOutput
    try { return ($raw | ConvertFrom-Json) } catch { throw 'probe_response_invalid' }
}
try {
    # Reuse successful network/provenance preflight; check only mutable state before triggering.
    # Never invoke Compose or modify any container/network from this execution script.
    $existing = Invoke-Probe 'status' $runId
    if (Test-Path -LiteralPath $checkpoint) {
        if ([IO.File]::ReadAllText($checkpoint).Trim() -ne $runId) { throw 'checkpoint_invalid' }
        Write-Output 'EXECUTION=RESUME_MONITORING_ONLY'
    } else {
        if ($existing.upstream_state -eq 'not_found') {
            $ready = Invoke-Probe 'start' ''
            Write-Output ($ready | ConvertTo-Json -Compress -Depth 10)
        }
        # Atomic create: never overwrite another invocation's checkpoint.
        $stream = [IO.File]::Open($checkpoint, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $bytes = [Text.Encoding]::UTF8.GetBytes($runId)
            $stream.Write($bytes, 0, $bytes.Length)
        } finally { $stream.Dispose() }
        if ($existing.upstream_state -eq 'not_found') {
            $trigger = @'
import json,re,subprocess,sys
run_id=sys.argv[1]
assert re.fullmatch(r'manual__full_egress_acceptance_[a-f0-9]{32}',run_id)
conf={'sources':['wuzzuf','egyincs','nti','devpost'],'endpoints':['jobs','lp_course'],'load_strategy':'full','allow_bootstrap':False}
try:
 result=subprocess.run(['airflow','dags','trigger','ingestion_sources','--run-id',run_id,'--conf',json.dumps(conf)],capture_output=True,text=True,timeout=90)
 print(json.dumps({'trigger_exit_code':result.returncode,'run_id':run_id}))
 raise SystemExit(result.returncode)
except subprocess.TimeoutExpired:
 print(json.dumps({'trigger':'timeout_state_requires_inspection'}))
 raise SystemExit(1)
'@
            $triggerResult = Invoke-DockerCommand -Arguments @('exec', '-i', $scheduler, 'python', '-', $runId) -StandardInput $trigger
            $triggerCode = $triggerResult.ExitCode
            $triggerOutput = $triggerResult.StandardOutput
            Write-Output $triggerOutput
            if ($triggerCode -ne 0) { throw 'trigger_unconfirmed_do_not_retrigger' }
        } else { Write-Output 'EXECUTION=EXISTING_DETERMINISTIC_RUN_MONITORING_ONLY' }
    }
    Write-Output "ACCEPTANCE_RUN_ID=$runId"
    $deadline = [DateTime]::UtcNow.AddHours(16)
    $downstreamDeadline = $null
    $last = ''
    do {
        $status = Invoke-Probe 'status' $runId
        $compact = $status | ConvertTo-Json -Compress -Depth 10
        if ($compact -ne $last) { Write-Output $compact; $last = $compact }
        if ($status.upstream_state -eq 'not_found') { throw 'checkpoint_run_missing_do_not_retrigger' }
        if ($status.upstream_state -eq 'failed' -or @($status.downstream_states) -contains 'failed') {
            throw 'airflow_run_failed_preserve_evidence_no_automatic_recollection'
        }
        if ($status.upstream_state -eq 'success') {
            if (@($status.downstream_states).Count -eq 1 -and $status.downstream_states[0] -eq 'success') {
                $servingCode = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'verify_live_serving.py')
                $servingResult = Invoke-DockerCommand -Arguments @('exec', '-i', $scheduler, '/opt/loader-venv/bin/python', '-', $runId) -StandardInput $servingCode
                $servingExitCode = $servingResult.ExitCode
                $servingOutput = $servingResult.StandardOutput
                if ($servingExitCode -ne 0) { throw 'powerbi_serving_contract_failed' }
                try { $serving = $servingOutput | ConvertFrom-Json } catch { throw 'probe_response_invalid' }
                if ($serving.powerbi_serving_contract -ne 'PASSED') { throw 'powerbi_serving_contract_failed' }
                Write-Output 'AIRFLOW_END_TO_END_EXECUTION=SUCCESS'
                Write-Output 'OPERATIONAL_ACCEPTANCE=PENDING_EVIDENCE_REVIEW'
                Write-Summary 'AIRFLOW_AND_SERVING_SUCCESS'
                exit 0
            }
            if (@($status.downstream_states).Count -eq 0) {
                if ($null -eq $downstreamDeadline) { $downstreamDeadline = [DateTime]::UtcNow.AddMinutes(5) }
                if ([DateTime]::UtcNow -gt $downstreamDeadline) { throw 'downstream_handoff_missing' }
            }
        }
        Start-Sleep -Seconds 30
    } while ([DateTime]::UtcNow -lt $deadline)
    throw 'monitor_timeout_runs_left_untouched'
} catch {
    $known = @('readiness_or_status_probe_failed','probe_response_invalid','network_verification_failed','checkpoint_invalid',
        'trigger_unconfirmed_do_not_retrigger','checkpoint_run_missing_do_not_retrigger',
        'airflow_run_failed_preserve_evidence_no_automatic_recollection','downstream_handoff_missing','monitor_timeout_runs_left_untouched',
        'powerbi_serving_contract_failed')
    $code = [string]$_.Exception.Message
    if ($known -notcontains $code) { $code = 'unexpected_error_details_suppressed' }
    Write-Output "ACCEPTANCE_EXECUTION=STOPPED:$code"
    Write-Summary "STOPPED:$code"
    Write-Output 'Do not delete the checkpoint or retry collection. Return this sanitized output for review.'
    exit 1
}
