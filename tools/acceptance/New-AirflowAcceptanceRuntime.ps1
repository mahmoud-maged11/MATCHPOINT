<#
Create a private configuration for a fresh, isolated Airflow acceptance stack.
This script never creates databases/roles, runs a DAG, or starts collection.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^mp_airflow_v3_[A-Za-z0-9_]+$')][string]$WarehouseDatabase,
    [Parameter(Mandatory)][ValidatePattern('^mp_airflow_v3_[A-Za-z0-9_]+$')][string]$ClickHouseDatabase,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}$')][string]$AirflowImage,
    [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{40}$')][string]$GitSha,
    [ValidateRange(1,65535)][int]$BackendPort = 8080,
    [string]$OutputPath,
    [switch]$Start
)

$ErrorActionPreference = 'Stop'
$composeFile = Join-Path $PSScriptRoot '..\..\airflow\docker-compose.yml'
$composeFile = (Resolve-Path -LiteralPath $composeFile).Path
$OperationId = $null
$OperationOwner = $null
$Network = $null
$PostgresContainer = $null
$ClickHouseContainer = $null
$BackendContainer = $null

function Stop-Safe([string]$Code) { throw "acceptance_runtime_$Code" }

function New-HexSecret {
    $buffer = New-Object byte[] 32
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($buffer); return [Convert]::ToHexString($buffer).ToLowerInvariant() }
    finally { $generator.Dispose(); [Array]::Clear($buffer, 0, $buffer.Length) }
}

function Get-Container([string]$Name) {
    $json = & docker inspect --type container --format '{{json .}}' $Name 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $json) { Stop-Safe 'container_identity_failed' }
    try { return ($json | ConvertFrom-Json) }
    catch { Stop-Safe 'container_identity_failed' }
}

function Assert-TargetContainer([string]$Name, [string]$NetworkName) {
    $container = Get-Container $Name
    $labels = $container.Config.Labels
    $attached = @($container.NetworkSettings.Networks.PSObject.Properties.Name)
    $published = @($container.HostConfig.PortBindings.PSObject.Properties.Name)
    if ($labels.'matchpoint.operation' -ne $OperationId -or
        $labels.'matchpoint.owner' -ne $OperationOwner -or
        $container.State.Status -ne 'running' -or
        $attached -notcontains $NetworkName -or $published.Count -ne 0) {
        Stop-Safe 'target_isolation_failed'
    }
}

function Find-IsolatedAcceptanceTargets {
    $networkIds = @(& docker network ls -q 2>$null)
    if ($LASTEXITCODE -ne 0) { Stop-Safe 'docker_unavailable' }
    $foundNetworks = @()
    foreach ($id in $networkIds) {
        $json = & docker network inspect --format '{{json .}}' $id 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        try { $candidate = $json | ConvertFrom-Json } catch { continue }
        $labels = $candidate.Labels
        if ($candidate.Internal -eq $true -and
            $labels.'matchpoint.operation' -match '^[a-f0-9]{32}$' -and
            $labels.'matchpoint.owner' -match '(?i)acceptance') {
            $foundNetworks += $candidate
        }
    }
    if ($foundNetworks.Count -ne 1) { Stop-Safe 'acceptance_network_ambiguous' }

    $networkInfo = $foundNetworks[0]
    $script:OperationId = [string]$networkInfo.Labels.'matchpoint.operation'
    $script:OperationOwner = [string]$networkInfo.Labels.'matchpoint.owner'
    $script:Network = [string]$networkInfo.Name

    $containerIds = @(& docker ps -q 2>$null)
    if ($LASTEXITCODE -ne 0) { Stop-Safe 'docker_unavailable' }
    $targets = @()
    foreach ($id in $containerIds) {
        $container = Get-Container $id
        if ($container.Config.Labels.'matchpoint.operation' -ne $script:OperationId -or
            $container.Config.Labels.'matchpoint.owner' -ne $script:OperationOwner -or
            @($container.NetworkSettings.Networks.PSObject.Properties.Name) -notcontains $script:Network) { continue }
        $image = [string]$container.Config.Image
        $name = ([string]$container.Name).TrimStart('/')
        if ($image -match '(?i)postgres') { $role = 'postgres' }
        elseif ($image -match '(?i)clickhouse') { $role = 'clickhouse' }
        elseif ($image -match '(?i)backend' -or $name -match '(?i)backend') { $role = 'backend' }
        else { continue }
        $targets += [pscustomobject]@{ Role = $role; Name = $name }
    }
    foreach ($role in @('postgres', 'clickhouse', 'backend')) {
        $matches = @($targets | Where-Object Role -eq $role)
        if ($matches.Count -ne 1) { Stop-Safe 'acceptance_target_ambiguous' }
        switch ($role) {
            'postgres' { $script:PostgresContainer = $matches[0].Name }
            'clickhouse' { $script:ClickHouseContainer = $matches[0].Name }
            'backend' { $script:BackendContainer = $matches[0].Name }
        }
    }
    $script:project = "mpacc-af-$script:OperationId"
}

try {
    Find-IsolatedAcceptanceTargets
    if ($Network -notmatch [regex]::Escape($OperationId)) { Stop-Safe 'network_name_failed' }
    if ($WarehouseDatabase -eq $ClickHouseDatabase) { Stop-Safe 'database_scope_failed' }

    $networkJson = & docker network inspect --format '{{json .}}' $Network 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $networkJson) { Stop-Safe 'network_identity_failed' }
    try { $networkInfo = $networkJson | ConvertFrom-Json }
    catch { Stop-Safe 'network_identity_failed' }
    if ($networkInfo.Labels.'matchpoint.operation' -ne $OperationId -or
        $networkInfo.Labels.'matchpoint.owner' -ne $OperationOwner -or
        $networkInfo.Internal -ne $true) { Stop-Safe 'network_isolation_failed' }

    Assert-TargetContainer $PostgresContainer $Network
    Assert-TargetContainer $ClickHouseContainer $Network
    Assert-TargetContainer $BackendContainer $Network

    $imageRevision = & docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' $AirflowImage 2>$null
    if ($LASTEXITCODE -ne 0 -or $imageRevision.Trim() -ne $GitSha) { Stop-Safe 'candidate_image_identity_failed' }

    if (-not $OutputPath) {
        $OutputPath = Join-Path $env:LOCALAPPDATA "MATCHPOINT\acceptance\airflow-$OperationId.env"
    }
    $OutputPath = [IO.Path]::GetFullPath($OutputPath)
    if (Test-Path -LiteralPath $OutputPath) { Stop-Safe 'refusing_overwrite' }
    $directory = Split-Path -Parent $OutputPath
    [IO.Directory]::CreateDirectory($directory) | Out-Null

    $secrets = @{}
    foreach ($pair in @(
        @('INGEST_PASSWORD', 'Scoped acceptance ingestion password'),
        @('DBT_PASSWORD', 'Scoped acceptance dbt password'),
        @('LOADER_PASSWORD', 'Scoped acceptance loader password'),
        @('CH_PASSWORD', 'Scoped acceptance ClickHouse publisher password')
    )) {
        $secure = Read-Host $pair[1] -AsSecureString
        if ($secure.Length -lt 1) { Stop-Safe 'required_scoped_credential_missing' }
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToGlobalAllocUnicode($secure)
        try { $secrets[$pair[0]] = [Runtime.InteropServices.Marshal]::PtrToStringUni($ptr) }
        finally { [Runtime.InteropServices.Marshal]::ZeroFreeGlobalAllocUnicode($ptr) }
    }

    $afDbPassword = New-HexSecret
    $fernetBytes = New-Object byte[] 32
    $fernetGenerator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $fernetGenerator.GetBytes($fernetBytes); $afFernet = [Convert]::ToBase64String($fernetBytes) }
    finally { $fernetGenerator.Dispose(); [Array]::Clear($fernetBytes, 0, $fernetBytes.Length) }
    $afJwt = New-HexSecret
    $afApi = New-HexSecret
    $airflowUserPassword = New-HexSecret
    $rejectionKey = New-HexSecret
    $snapshotKey = New-HexSecret

    $values = [ordered]@{
        ENV_ID = 'mpacc-acceptance'
        AIRFLOW_IMAGE = $AirflowImage
        AIRFLOW_UID = '50000'
        AF_API_PORT = '0'
        AF_DB_PASSWORD = $afDbPassword
        AF_FERNET_KEY = $afFernet
        AF_JWT_SECRET = $afJwt
        AF_API_SECRET_KEY = $afApi
        AF_SIMPLE_AUTH_MANAGER_USERS = "acceptance:$airflowUserPassword"
        WAREHOUSE_NETWORK = $Network
        WAREHOUSE_HOST = $PostgresContainer
        WAREHOUSE_PORT = '5432'
        WAREHOUSE_DB = $WarehouseDatabase
        INGEST_USER = 'matchpoint_ingest_runtime'
        INGEST_PASSWORD = $secrets.INGEST_PASSWORD
        DBT_USER = 'matchpoint_dbt_runtime'
        DBT_PASSWORD = $secrets.DBT_PASSWORD
        LOADER_USER = 'matchpoint_loader_runtime'
        LOADER_PASSWORD = $secrets.LOADER_PASSWORD
        CH_HOST = $ClickHouseContainer
        CH_PORT = '8123'
        CH_DATABASE = $ClickHouseDatabase
        CH_USER = 'matchpoint_publish_runtime'
        CH_PASSWORD = $secrets.CH_PASSWORD
        MATCHPOINT_BACKEND_BASE_URL = "http://${BackendContainer}:$BackendPort"
        REJECTION_FINGERPRINT_KEY = $rejectionKey
        SNAPSHOT_ENCRYPTION_KEY = $snapshotKey
        MATCHPOINT_COLLECTOR_POOL_SLOTS = '2'
        GIT_SHA = $GitSha
    }

    $content = ($values.GetEnumerator() | ForEach-Object {
        $literal = ([string]$_.Value).Replace("'", "\'")
        "$($_.Key)='$literal'"
    }) -join "`n"
    $encoding = New-Object Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($OutputPath, $content + "`n", $encoding)

    $currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = New-Object Security.AccessControl.FileSecurity
    $acl.SetOwner($currentSid)
    $acl.SetAccessRuleProtection($true, $false)
    $rule = New-Object Security.AccessControl.FileSystemAccessRule(
        $currentSid, 'FullControl', 'Allow'
    )
    $acl.AddAccessRule($rule)
    Set-Acl -LiteralPath $OutputPath -AclObject $acl

    & docker compose -p $project -f $composeFile --env-file $OutputPath config --quiet 2>$null
    if ($LASTEXITCODE -ne 0) { Stop-Safe 'compose_validation_failed' }

    if ($Start) {
        & docker compose -p $project -f $composeFile --env-file $OutputPath up -d --no-build 2>$null
        if ($LASTEXITCODE -ne 0) { Stop-Safe 'compose_start_failed' }
    }

    Write-Output "PRIVATE_ACCEPTANCE_CONFIG_CREATED=True"
    Write-Output "COMPOSE_VALID=True"
    Write-Output "SCHEDULER_STACK_STARTED=$([bool]$Start)"
    Write-Output 'DAGS_TRIGGERED=False'
    Write-Output 'DATABASE_OBJECTS_MODIFIED=False'
}
catch {
    if ($OutputPath -and (Test-Path -LiteralPath $OutputPath)) { Remove-Item -LiteralPath $OutputPath -Force -ErrorAction SilentlyContinue }
    if ($_.Exception.Message -like 'acceptance_runtime_*') { throw }
    Stop-Safe 'provisioning_failed'
}
finally {
    foreach ($key in @($secrets.Keys)) { $secrets[$key] = $null }
    $secure = $null
    $fernetBytes = $null
    $afDbPassword = $null; $afFernet = $null; $afJwt = $null; $afApi = $null
    $airflowUserPassword = $null; $rejectionKey = $null; $snapshotKey = $null
    $values = $null; $content = $null
}
