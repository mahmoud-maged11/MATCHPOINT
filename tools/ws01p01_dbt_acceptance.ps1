param([switch]$TestOnly)
$ErrorActionPreference = 'Stop'
$expectedUser = 'MEGOZZ\Zalot'
$operationId = '89d0931cfe0d4322845a36217df47f0c'
$containerName = 'mp-ws01p00-pg-' + $operationId
$networkName = 'mp-ws01p00-net-' + $operationId
$credentialPath = Join-Path $env:TEMP ('ws01p00-credential-' + $operationId + '.clixml')
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$acceptanceImage = 'matchpoint-dbt:1.0'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($identity -ne $expectedUser) { throw 'authorized_identity_required' }
if (-not (Test-Path -LiteralPath $credentialPath)) { throw 'required_file_missing' }
$acl = Get-Acl -LiteralPath $credentialPath
$owner = $acl.Owner
if ($owner -ne $expectedUser -or -not $acl.AreAccessRulesProtected) { throw 'credential_acl_invalid' }
$allowed = @($acl.Access | Where-Object { $_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Value -notin @($expectedUser, 'NT AUTHORITY\SYSTEM') })
if ($allowed.Count -gt 0) { throw 'credential_acl_principals_invalid' }
$container = (& docker inspect --format '{{json .}}' $containerName 2>$null | ConvertFrom-Json)
if ($LASTEXITCODE -ne 0 -or $container.Config.Labels.'matchpoint.operation' -ne $operationId -or $container.Config.Labels.'matchpoint.owner' -ne ('ws01p00-' + $operationId) -or $container.State.Status -ne 'running' -or $container.HostConfig.NetworkMode -ne $networkName -or $container.HostConfig.PortBindings.Count -gt 0) { throw 'disposable_container_validation_failed' }
$network = (& docker network inspect --format '{{json .}}' $networkName 2>$null | ConvertFrom-Json)
if ($LASTEXITCODE -ne 0 -or $network.Labels.'matchpoint.operation' -ne $operationId -or $network.Labels.'matchpoint.owner' -ne ('ws01p00-' + $operationId)) { throw 'disposable_network_validation_failed' }
$attached = @($network.Containers.PSObject.Properties.Name)
if ($attached.Count -ne 1 -or $attached[0] -ne $container.Id) { throw 'disposable_network_attachment_invalid' }
$images = & docker image ls --format '{{.Repository}}:{{.Tag}}'
if ($LASTEXITCODE -ne 0 -or $images -notcontains $acceptanceImage) { throw 'acceptance_image_unavailable' }
$credential = Import-Clixml -LiteralPath $credentialPath
if ($credential -isnot [pscredential] -or $credential.UserName -ne 'mp_accept') { throw 'credential_identity_invalid' }
$env:WS01P00_DB_HOST = $containerName
$env:WS01P00_DB_NAME = 'mp_accept'
$env:WS01P00_DB_USER = $credential.UserName
$env:WS01P00_DB_PASSWORD = $credential.GetNetworkCredential().Password
try {
    $env:POSTGRES_HOST = $containerName
    $env:POSTGRES_DB = 'mp_accept'
    $env:POSTGRES_USER = $credential.UserName
    $env:POSTGRES_PASSWORD = $credential.GetNetworkCredential().Password
    $verbs = @('run','test')
    if ($TestOnly) { $verbs = @('test') }
    foreach ($verb in $verbs) {
        $dockerArgs = @('run','--rm','--pull=never','--network',$networkName,
            '--volume',($repo + ':/workspace:ro'),'--workdir','/workspace/dbt',
            '--env','POSTGRES_HOST','--env','POSTGRES_DB','--env','POSTGRES_USER','--env','POSTGRES_PASSWORD',
            '--entrypoint','dbt',$acceptanceImage,$verb,'--profiles-dir','/workspace/dbt',
            '--target-path','/tmp/ws01p01-target','--log-path','/tmp/ws01p01-logs',
            '--select','stg_bronze__source_listings')
        if ($verb -eq 'test') { $dockerArgs += @('--exclude','test_name:relationships') }
        $dbtOutput = & docker @dockerArgs 2>&1
        if ($LASTEXITCODE -ne 0) {
            $safeFailures = @($dbtOutput | ForEach-Object {
                if ($_ -match '(?:Failure|Error) in test ([A-Za-z0-9_]+)') { $Matches[1] }
            } | Select-Object -Unique)
            Write-Output ('scenario=dbt_' + $verb + '_grant_contract; result=fail; exit_code=' + $LASTEXITCODE)
            if ($safeFailures.Count -gt 0) { Write-Output ('failed_tests=' + ($safeFailures -join ',')) }
            exit $LASTEXITCODE
        }
        Write-Output ('scenario=dbt_' + $verb + '_grant_contract; result=pass')
        $dbtOutput = $null
    }
}
finally {
    Remove-Item Env:\WS01P00_DB_HOST, Env:\WS01P00_DB_NAME, Env:\WS01P00_DB_USER, Env:\WS01P00_DB_PASSWORD -ErrorAction SilentlyContinue
    Remove-Item Env:\POSTGRES_HOST, Env:\POSTGRES_DB, Env:\POSTGRES_USER, Env:\POSTGRES_PASSWORD -ErrorAction SilentlyContinue
    $credential = $null
}
