# Windows PowerShell 5.1: exercise the actual probe function; no process may start.
$ErrorActionPreference = 'Stop'
$entrypoint = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\Invoke-AirflowFullAcceptance.ps1'))
$tokens=$null;$parseErrors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseFile($entrypoint,[ref]$tokens,[ref]$parseErrors)
if($parseErrors.Count){throw 'harness_parse_failed'}
$definition=@($ast.FindAll({param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Invoke-Probe'},$true))
if($definition.Count -ne 1){throw 'probe_function_not_unique'}
Invoke-Expression $definition[0].Extent.Text
$scheduler='isolated-test-scheduler'
$probe='read-only-probe-sentinel'
$script:nextExit=0;$script:nextOutput='{"mode":"start","active_dag_runs":0}'
$script:calls=@()
function Invoke-DockerCommand {
    param([Parameter(Mandatory=$true)][string[]]$Arguments,[string]$StandardInput)
    if(@($Arguments|Where-Object{[string]::IsNullOrEmpty($_)}).Count){throw 'empty_native_argument'}
    if($StandardInput -ne 'read-only-probe-sentinel'){throw 'stdin_changed'}
    if($Arguments -contains 'trigger'){throw 'trigger_forbidden_in_test'}
    $script:calls+=,@($Arguments)
    return [pscustomobject]@{ExitCode=$script:nextExit;StandardOutput=$script:nextOutput;StandardError='private-test-value'}
}
$result=Invoke-Probe 'start' ''
if($result.active_dag_runs -ne 0 -or $script:calls[-1].Count -ne 6 -or $script:calls[-1][-1] -ne 'start'){throw 'start_argument_regression'}
$script:nextOutput='{"upstream_state":"not_found"}'
$id='manual__full_egress_acceptance_f2395e2d2acd468aa10d68d69d5bc5d7'
$result=Invoke-Probe 'status' $id
if($result.upstream_state -ne 'not_found' -or $script:calls[-1].Count -ne 7 -or $script:calls[-1][-1] -ne $id){throw 'status_identity_regression'}
$script:nextExit=7
try{Invoke-Probe 'start' '';throw 'nonzero_accepted'}catch{if($_.Exception.Message -ne 'readiness_or_status_probe_failed'){throw 'nonzero_contract_regression'}}
$script:nextExit=0;$script:nextOutput='invalid-json-private-value'
try{Invoke-Probe 'start' '';throw 'invalid_json_accepted'}catch{if($_.Exception.Message -ne 'probe_response_invalid'){throw 'json_contract_regression'}}
Write-Output 'POWERSHELL_51_FOCUSED_CASES=4_PASSED PROCESS_STARTS=0 DAG_TRIGGERS=0'
