# Mock every Docker operation; preserve the real wrapper control flow.
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$source=Get-Content -Raw (Join-Path $root 'Invoke-EgyincsSelectiveRecovery.ps1')
$tokens=$null;$errors=$null
$ast=[System.Management.Automation.Language.Parser]::ParseInput($source,[ref]$tokens,[ref]$errors)
if($errors.Count){throw 'wrapper_parse_failed'}
$definition=@($ast.FindAll({param($n)$n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Invoke-DockerCommand'},$true))
if($definition.Count -ne 1){throw 'process_helper_not_unique'}
$mock=@'
function Invoke-DockerCommand {
 param([Parameter(Mandatory=$true)][string[]]$Arguments,[string]$StandardInput)
 if($Arguments -contains '--execute'){
  Add-Content $env:RECOVERY_TEST_CALLS 'clear'
  return [pscustomobject]@{ExitCode=0;StandardOutput='{"recovery":"queued_existing_run"}'}
 }
 if($StandardInput.Contains('def diagnostic():')){
  Add-Content $env:RECOVERY_TEST_CALLS 'connectivity'
  if($env:RECOVERY_TEST_SCENARIO -eq 'connectivity_failed'){return [pscustomobject]@{ExitCode=2;StandardOutput='{"connectivity":"failed"}'}}
  return [pscustomobject]@{ExitCode=0;StandardOutput='{"connectivity":"passed"}'}
 }
 Add-Content $env:RECOVERY_TEST_CALLS 'check'
 return [pscustomobject]@{ExitCode=0;StandardOutput='{"recovery":"prerequisites_passed"}'}
}
'@
$modified=$source.Replace($definition[0].Extent.Text,$mock)
$testRoot=Join-Path $env:TEMP ('egyincs-recovery-wrapper-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $testRoot|Out-Null
foreach($case in @('check_only','connectivity_failed','execute')){
 $dir=Join-Path $testRoot $case;New-Item -ItemType Directory $dir|Out-Null
 foreach($file in @('recover_egyincs_same_run.py','probe_egyincs_courses_connectivity.py','egyincs_recovery_compatibility.json')){Copy-Item (Join-Path $root $file) $dir -ErrorAction Stop}
 [IO.File]::WriteAllText((Join-Path $dir 'Invoke-EgyincsSelectiveRecovery.ps1'),$modified)
 [IO.File]::WriteAllText((Join-Path $dir 'Invoke-AirflowFullAcceptance.ps1'),"param([string]`$OperationId)`nif(`$OperationId -ne 'f2395e2d2acd468aa10d68d69d5bc5d7'){throw 'wrong_operation'}`nAdd-Content `$env:RECOVERY_TEST_CALLS 'monitor'`n")
 $private=Join-Path $dir 'MATCHPOINT\acceptance\fresh-1b984359495b4a0fb968caaff605b79f'
 New-Item -ItemType Directory $private -Force|Out-Null
 [IO.File]::WriteAllText((Join-Path $private 'full-egress-f2395e2d2acd468aa10d68d69d5bc5d7-run-id.txt'),'manual__full_egress_acceptance_f2395e2d2acd468aa10d68d69d5bc5d7')
 $runner=@'
param($CaseRoot,$Scenario)
$env:LOCALAPPDATA=$CaseRoot
$env:RECOVERY_TEST_SCENARIO=$Scenario
$env:RECOVERY_TEST_CALLS=Join-Path $CaseRoot 'calls.txt'
$argsToPass=@{RuntimeSha=('a'*40)}
if($Scenario -eq 'check_only'){$argsToPass.CheckOnly=$true}
& (Join-Path $CaseRoot 'Invoke-EgyincsSelectiveRecovery.ps1') @argsToPass
'@
 [IO.File]::WriteAllText((Join-Path $dir 'runner.ps1'),$runner)
 $info=New-Object Diagnostics.ProcessStartInfo
 $info.FileName=(Get-Command powershell.exe).Source
 $info.Arguments='-NoProfile -ExecutionPolicy Bypass -File "'+(Join-Path $dir 'runner.ps1')+'" "'+$dir+'" '+$case
 $info.UseShellExecute=$false;$info.CreateNoWindow=$true
 $info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
 $process=New-Object Diagnostics.Process;$process.StartInfo=$info
 if(-not $process.Start()){throw 'mock_process_start_failed'}
 $stdout=$process.StandardOutput.ReadToEndAsync();$stderr=$process.StandardError.ReadToEndAsync()
 $process.WaitForExit();$exitCode=$process.ExitCode
 $null=$stdout.GetAwaiter().GetResult();$null=$stderr.GetAwaiter().GetResult();$process.Dispose()
 $calls=@(Get-Content (Join-Path $dir 'calls.txt'))
 $expected=if($case -eq 'check_only'){'check'}elseif($case -eq 'connectivity_failed'){'check,connectivity'}else{'check,connectivity,clear,monitor'}
 if(($calls -join ',') -ne $expected){throw 'unsafe_recovery_call_sequence'}
 if(($case -eq 'connectivity_failed' -and $exitCode -eq 0) -or ($case -ne 'connectivity_failed' -and $exitCode -ne 0)){throw 'recovery_exit_contract_failed'}
 Write-Output "SCENARIO=$case PASSED ACTUAL_DOCKER_CALLS=0"
}
