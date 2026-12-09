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
    [switch]$CheckOnly,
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
$secrets = @{}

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
    $unsafePublished = $false
    $portBindings = $container.HostConfig.PortBindings
    if ($null -ne $portBindings) {
        foreach ($bindingGroup in $portBindings.PSObject.Properties) {
            foreach ($binding in @($bindingGroup.Value)) {
                if ($binding.HostIp -notin @('127.0.0.1', '::1')) { $unsafePublished = $true }
            }
        }
    }
    if ($labels.'matchpoint.operation' -ne $OperationId -or
        $labels.'matchpoint.owner' -ne $OperationOwner -or
        $container.State.Status -ne 'running' -or
        $attached -notcontains $NetworkName -or $unsafePublished) {
        Stop-Safe 'target_isolation_failed'
    }
}

function Assert-DatabaseVolume([string]$ContainerName, [string]$Destination) {
    $container = Get-Container $ContainerName
    $mounts = @($container.Mounts | Where-Object { $_.Destination -eq $Destination })
    if ($mounts.Count -ne 1) { Stop-Safe 'database_volume_missing' }
    $mount = $mounts[0]
    if ($mount.Type -eq 'volume') {
        $json = & docker volume inspect --format '{{json .}}' $mount.Name 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $json) { Stop-Safe 'database_volume_identity_failed' }
        try { $volume = $json | ConvertFrom-Json } catch { Stop-Safe 'database_volume_identity_failed' }
        $labeledForOperation = (
            $volume.Labels.'matchpoint.operation' -eq $OperationId -and
            $volume.Labels.'matchpoint.owner' -eq $OperationOwner
        )
        if (-not $labeledForOperation) {
            $operationInName = $mount.Name -match [regex]::Escape($OperationId)
            $users = @(& docker ps -aq --filter "volume=$($mount.Name)" 2>$null)
            if ($LASTEXITCODE -ne 0 -or -not $operationInName -or
                $users.Count -ne 1 -or $users[0] -ne $container.Id) {
                Stop-Safe 'database_volume_isolation_failed'
            }
        }
    }
    elseif ($mount.Type -eq 'bind') {
        if ($mount.Source -notmatch '(?i)acceptance' -or
            $mount.Source -notmatch [regex]::Escape($OperationId)) { Stop-Safe 'database_volume_isolation_failed' }
    }
    else { Stop-Safe 'database_volume_isolation_failed' }
}

function Find-IsolatedAcceptanceTargets {
    $containerIds = @(& docker ps -q 2>$null)
    if ($LASTEXITCODE -ne 0) { Stop-Safe 'docker_unavailable' }
    $attached = @()
    foreach ($id in $containerIds) {
        $container = Get-Container $id
        $labels = $container.Config.Labels
        if ($container.State.Status -ne 'running' -or
            $labels.'matchpoint.operation' -notmatch '^[a-f0-9]{32}$' -or
            $labels.'matchpoint.owner' -notmatch '(?i)acceptance') { continue }
        foreach ($networkName in @($container.NetworkSettings.Networks.PSObject.Properties.Name)) {
            $attached += [pscustomobject]@{
                Operation = [string]$labels.'matchpoint.operation'
                Owner = [string]$labels.'matchpoint.owner'
                Network = [string]$networkName
                Container = $container
            }
        }
    }

    $eligible = @()
    foreach ($networkName in @($attached.Network | Sort-Object -Unique)) {
        $json = & docker network inspect --format '{{json .}}' $networkName 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        try { $networkInfo = $json | ConvertFrom-Json } catch { continue }
        $operation = [string]$networkInfo.Labels.'matchpoint.operation'
        $owner = [string]$networkInfo.Labels.'matchpoint.owner'
        if ($networkInfo.Internal -ne $true -or
            $operation -notmatch '^[a-f0-9]{32}$' -or
            $owner -notmatch '(?i)acceptance') { continue }

        $targets = @()
        foreach ($entry in @($attached | Where-Object {
            $_.Network -eq $networkName -and
            $_.Operation -eq $operation -and $_.Owner -eq $owner
        })) {
            $container = $entry.Container
            $image = [string]$container.Config.Image
            $name = ([string]$container.Name).TrimStart('/')
            if ($image -match '(?i)postgres') { $role = 'postgres' }
            elseif ($image -match '(?i)clickhouse') { $role = 'clickhouse' }
            elseif ($image -match '(?i)backend' -or $name -match '(?i)backend') { $role = 'backend' }
            else { continue }
            $targets += [pscustomobject]@{ Role = $role; Name = $name }
        }
        $roleNames = @{}
        $complete = $true
        foreach ($role in @('postgres', 'clickhouse', 'backend')) {
            $matches = @($targets | Where-Object Role -eq $role)
            if ($matches.Count -ne 1) { $complete = $false; break }
            $roleNames[$role] = $matches[0].Name
        }
        if ($complete) {
            $eligible += [pscustomobject]@{
                Network = $networkName; Operation = $operation; Owner = $owner
                Postgres = $roleNames.postgres; ClickHouse = $roleNames.clickhouse
                Backend = $roleNames.backend
            }
        }
    }
    if ($eligible.Count -ne 1) { Stop-Safe 'acceptance_target_ambiguous' }
    $target = $eligible[0]
    $script:OperationId = $target.Operation
    $script:OperationOwner = $target.Owner
    $script:Network = $target.Network
    $script:PostgresContainer = $target.Postgres
    $script:ClickHouseContainer = $target.ClickHouse
    $script:BackendContainer = $target.Backend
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
    Assert-DatabaseVolume $PostgresContainer '/var/lib/postgresql/data'
    Assert-DatabaseVolume $ClickHouseContainer '/var/lib/clickhouse'

    $imageLabelsJson = & docker image inspect --format '{{json .Config.Labels}}' $AirflowImage 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $imageLabelsJson) { Stop-Safe 'candidate_image_identity_failed' }
    try { $imageLabels = $imageLabelsJson | ConvertFrom-Json }
    catch { Stop-Safe 'candidate_image_identity_failed' }
    if ($imageLabels.'org.opencontainers.image.revision' -ne $GitSha) { Stop-Safe 'candidate_image_identity_failed' }

    if ($CheckOnly) {
        Write-Output 'ACCEPTANCE_TARGETS_ISOLATED=True'
        Write-Output 'DATABASE_TARGET_NAMES_ACCEPTANCE_SCOPED=True'
        Write-Output 'DATABASE_VOLUMES_ISOLATED=True'
        Write-Output 'CANDIDATE_IMAGE_REVISION_MATCH=True'
        Write-Output 'SECRETS_READ=False'
        Write-Output 'DATABASE_OBJECTS_MODIFIED=False'
        return
    }

    if (-not $OutputPath) {
        $OutputPath = Join-Path $env:LOCALAPPDATA "MATCHPOINT\acceptance\airflow-$OperationId.env"
    }
    $OutputPath = [IO.Path]::GetFullPath($OutputPath)
    if (Test-Path -LiteralPath $OutputPath) { Stop-Safe 'refusing_overwrite' }
    $directory = Split-Path -Parent $OutputPath
    [IO.Directory]::CreateDirectory($directory) | Out-Null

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
    if ($_.InvocationInfo.ScriptLineNumber) { Write-Output "PROVISIONER_FAILURE_LINE=$($_.InvocationInfo.ScriptLineNumber)" }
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
