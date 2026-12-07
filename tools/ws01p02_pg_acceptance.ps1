$ErrorActionPreference = 'Stop'
$expectedUser = 'MEGOZZ\Zalot'
$operationId = '89d0931cfe0d4322845a36217df47f0c'
$containerName = 'mp-ws01p00-pg-' + $operationId
$networkName = 'mp-ws01p00-net-' + $operationId
$credentialPath = Join-Path $env:TEMP ('ws01p00-credential-' + $operationId + '.clixml')
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$acceptanceImage = 'matchpoint-ws01p00-acceptance:local'
$pythonInterpreter = '/usr/local/bin/python'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($identity -ne $expectedUser) { throw 'authorized_identity_required' }
if (-not (Test-Path -LiteralPath $credentialPath)) { throw 'required_file_missing' }
$acl = Get-Acl -LiteralPath $credentialPath
$owner = $acl.Owner
if ($owner -ne $expectedUser -or -not $acl.AreAccessRulesProtected) { throw 'credential_acl_invalid' }
$allowed = @($acl.Access | Where-Object { $_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Value -notin @($expectedUser, 'NT AUTHORITY\SYSTEM') })
if ($allowed.Count -gt 0) { throw 'credential_acl_principals_invalid' }
$containerFormat = '{{.Id}}|{{index .Config.Labels \"matchpoint.operation\"}}|{{index .Config.Labels \"matchpoint.owner\"}}|{{.State.Status}}|{{.HostConfig.NetworkMode}}|{{len .HostConfig.PortBindings}}'
$containerMetadata = & docker container inspect --format $containerFormat $containerName 2>$null

if ($LASTEXITCODE -ne 0) { throw 'disposable_container_unavailable' }

$fields = $containerMetadata -split '\|'
if ($fields.Count -ne 6 -or
    $fields[1] -ne $operationId -or
    $fields[2] -ne ('ws01p00-' + $operationId) -or
    $fields[3] -ne 'running' -or
    $fields[4] -ne $networkName -or
    $fields[5] -ne '0') {
    throw 'disposable_container_validation_failed'
}

$networkFormat = '{{index .Labels \"matchpoint.operation\"}}|{{index .Labels \"matchpoint.owner\"}}|{{len .Containers}}|{{range $id, $c := .Containers}}{{$id}}{{end}}'
$networkMetadata = & docker network inspect --format $networkFormat $networkName 2>$null

if ($LASTEXITCODE -ne 0) { throw 'disposable_network_unavailable' }

$networkFields = $networkMetadata -split '\|'
if ($networkFields.Count -ne 4 -or
    $networkFields[0] -ne $operationId -or
    $networkFields[1] -ne ('ws01p00-' + $operationId) -or
    $networkFields[2] -ne '1' -or
    $networkFields[3] -ne $fields[0]) {
    throw 'disposable_network_validation_failed'
}

Write-Output 'ISOLATION_GUARD=PASSED'
$images = & docker image ls --format '{{.Repository}}:{{.Tag}}'
if ($LASTEXITCODE -ne 0 -or $images -notcontains $acceptanceImage) { throw 'acceptance_image_unavailable' }
$credential = Import-Clixml -LiteralPath $credentialPath
if ($credential -isnot [pscredential] -or $credential.UserName -ne 'mp_accept') { throw 'credential_identity_invalid' }
$env:WS01P00_DB_HOST = $containerName
$env:WS01P00_DB_NAME = 'mp_accept'
$env:WS01P00_DB_USER = $credential.UserName
$env:WS01P00_DB_PASSWORD = $credential.GetNetworkCredential().Password
try {
    $containerPath = '/workspace/tools/ws01p02_pg_acceptance.py'
    $dockerArgs = @('run','--rm','--pull=never','--network',$networkName,'--volume',($repo + ':/workspace:ro'),'--workdir','/workspace','--env','WS01P00_DB_HOST','--env','WS01P00_DB_NAME','--env','WS01P00_DB_USER','--env','WS01P00_DB_PASSWORD','--entrypoint',$pythonInterpreter,$acceptanceImage,$containerPath)
    if ($dockerArgs.Count -ne 21 -or $dockerArgs[0] -ne 'run' -or $dockerArgs[2] -ne '--pull=never' -or $dockerArgs[3] -ne '--network' -or $dockerArgs[4] -ne $networkName -or $dockerArgs[5] -ne '--volume' -or $dockerArgs[9] -ne '--env' -or $dockerArgs[11] -ne '--env' -or $dockerArgs[13] -ne '--env' -or $dockerArgs[15] -ne '--env' -or $dockerArgs[17] -ne '--entrypoint' -or $dockerArgs[18] -ne $pythonInterpreter -or $dockerArgs[-2] -ne $acceptanceImage -or $dockerArgs[-1] -ne $containerPath) { throw 'acceptance_container_arguments_invalid' }
    & docker @dockerArgs
    $pythonExitCode = $LASTEXITCODE
    if ($pythonExitCode -ne 0) {
        Write-Output ('python_exit_code=' + $pythonExitCode)
        exit $pythonExitCode
    }
}
finally {
    Remove-Item Env:\WS01P00_DB_HOST, Env:\WS01P00_DB_NAME, Env:\WS01P00_DB_USER, Env:\WS01P00_DB_PASSWORD -ErrorAction SilentlyContinue
    $credential = $null
}
