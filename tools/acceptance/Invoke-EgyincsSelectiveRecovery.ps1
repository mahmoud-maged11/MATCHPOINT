# User-run only. CheckOnly performs no source requests or task clearing.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9]{40}$')][string]$RuntimeSha,
    [switch]$CheckOnly
)
$ErrorActionPreference='Stop'
$scheduler='mpacc-af-1b984359495b4a0fb968caaff605b79f-airflow-scheduler-1'
$operation='f2395e2d2acd468aa10d68d69d5bc5d7'
$expectedRun="manual__full_egress_acceptance_$operation"
$checkpoint=Join-Path $env:LOCALAPPDATA "MATCHPOINT\acceptance\fresh-1b984359495b4a0fb968caaff605b79f\full-egress-$operation-run-id.txt"
if(-not(Test-Path -LiteralPath $checkpoint -PathType Leaf) -or [IO.File]::ReadAllText($checkpoint).Trim() -ne $expectedRun){throw 'existing_full_run_checkpoint_mismatch'}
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


$proof=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'egyincs_recovery_compatibility.json') -ErrorAction Stop
$encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($proof))
$recovery="import os,base64`nos.environ['MATCHPOINT_RECOVERY_PROOF']=base64.b64decode('$encoded').decode('utf-8')`n"+(Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'recover_egyincs_same_run.py') -ErrorAction Stop)
$arguments=@('exec','-i',$scheduler,'python','-','--expected-runtime-sha',$RuntimeSha)
$check=Invoke-DockerCommand -Arguments $arguments -StandardInput $recovery
$checkCode=$check.ExitCode
if($checkCode -ne 0){throw 'selective_recovery_prerequisites_blocked_no_tasks_cleared'}
try{$checkResult=$check.StandardOutput|ConvertFrom-Json}catch{throw 'recovery_probe_response_invalid'}
Write-Output ($checkResult|ConvertTo-Json -Compress -Depth 8)
if($CheckOnly){return}
if($checkResult.recovery -eq 'prerequisites_passed'){
    $courseProbe=Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'probe_egyincs_courses_connectivity.py') -ErrorAction Stop
    $course=Invoke-DockerCommand -Arguments @('exec','-i',$scheduler,'/opt/collectors-venv/bin/python','-') -StandardInput $courseProbe
    $courseExitCode=$course.ExitCode
    try{$courseResult=$course.StandardOutput|ConvertFrom-Json}catch{throw 'courses_connectivity_response_invalid'}
    Write-Output ($courseResult|ConvertTo-Json -Compress -Depth 5)
    if($courseExitCode -ne 0 -or $courseResult.connectivity -ne 'passed'){throw 'courses_connectivity_failed_no_tasks_cleared'}
    $execution=Invoke-DockerCommand -Arguments ($arguments+@('--execute')) -StandardInput $recovery
    $executionExitCode=$execution.ExitCode
    if($executionExitCode -ne 0){throw 'recovery_outcome_requires_inspection_never_automatically_clear_again'}
    try{$executionResult=$execution.StandardOutput|ConvertFrom-Json}catch{throw 'recovery_execution_response_invalid'}
    Write-Output ($executionResult|ConvertTo-Json -Compress -Depth 8)
    if($executionResult.recovery -notin @('queued_existing_run','monitor_existing_only')){throw 'unexpected_recovery_outcome'}
}elseif($checkResult.recovery -ne 'monitor_existing_only'){
    throw 'unexpected_recovery_check_outcome'
}
& (Join-Path $PSScriptRoot 'Invoke-AirflowFullAcceptance.ps1') -OperationId $operation