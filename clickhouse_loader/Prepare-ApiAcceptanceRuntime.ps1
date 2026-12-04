$ErrorActionPreference = 'Stop'

try {
    $sourcePath = 'C:\Users\Zalot\Graduation-Project-backend-integration\.runtime\backend-separation-acceptance.env'
    $credentialPath = Join-Path $PSScriptRoot '..\.runtime\clickhouse-acceptance.credentials.json'
    $targetPath = Join-Path $PSScriptRoot '..\.runtime\api-clickhouse-live.env'

    function Reveal([string]$Value) {
        $secure = ConvertTo-SecureString $Value
        $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try {
            [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
        }
        finally {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        }
    }

    if (-not (Test-Path -LiteralPath $sourcePath)) { throw 'backend acceptance configuration is missing' }
    if (-not (Test-Path -LiteralPath $credentialPath)) { throw 'ClickHouse acceptance credentials are missing' }

    $source = @{}
    foreach ($line in Get-Content -LiteralPath $sourcePath) {
        if ($line -match '^\s*([^#=]+?)\s*=\s*(.*)\s*$') {
            $source[$matches[1].Trim()] = $matches[2].Trim().Trim('"')
        }
    }
    $credentials = Get-Content -Raw -LiteralPath $credentialPath | ConvertFrom-Json
    $pgPassword = Reveal $credentials.postgres_password
    $clickHousePassword = Reveal $credentials.clickhouse_password

    $required = @{
        applicationConnection = $source['ConnectionStrings__ApplicationDatabase']
        jwtSecret = $source['Jwt__SecretKey']
        postgresHost = $credentials.postgres_host
        postgresPort = $credentials.postgres_port
        postgresDatabase = $credentials.postgres_database
        postgresUser = $credentials.postgres_user
        postgresPassword = $pgPassword
        clickHouseHost = $credentials.clickhouse_host
        clickHousePort = $credentials.clickhouse_port
        clickHouseDatabase = $credentials.clickhouse_database
        clickHouseUser = $credentials.clickhouse_user
        clickHousePassword = $clickHousePassword
    }
    foreach ($entry in $required.GetEnumerator()) {
        if ([string]::IsNullOrWhiteSpace([string]$entry.Value)) { throw "required runtime setting is empty: $($entry.Key)" }
    }

    if (-not (Test-Path -LiteralPath $targetPath)) {
        [IO.File]::WriteAllBytes($targetPath, [byte[]]@())
        $newAcl = New-Object Security.AccessControl.FileSecurity
        $newAcl.SetAccessRuleProtection($true, $false)
        $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User
        $newAcl.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($sid, 'FullControl', 'Allow')))
        [IO.File]::SetAccessControl($targetPath, $newAcl)
    }
    $acl = [IO.File]::GetAccessControl($targetPath)
    if (-not $acl.AreAccessRulesProtected) { throw 'runtime file ACL is not protected' }
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $hasOwnerFullControl = @($acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | Where-Object {
        $_.IdentityReference.Value -eq $sid -and $_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -eq [Security.AccessControl.FileSystemRights]::FullControl
    }).Count -gt 0
    if (-not $hasOwnerFullControl) { throw 'runtime file ACL does not grant the current user full control' }

    $applicationConnection = $source['ConnectionStrings__ApplicationDatabase'] -replace '(?i)Host=[^;]+', 'Host=host.docker.internal'
    $warehouseConnection = "Host=host.docker.internal;Port=$($credentials.postgres_port);Database=$($credentials.postgres_database);Username=$($credentials.postgres_user);Password=$pgPassword;Search Path=gold;"
    $lines = @(
        'ASPNETCORE_URLS=http://0.0.0.0:5081',
        'ASPNETCORE_ENVIRONMENT=Development',
        "ConnectionStrings__ApplicationDatabase=$applicationConnection",
        "ConnectionStrings__WarehouseDatabase=$warehouseConnection",
        "Jwt__SecretKey=$($source['Jwt__SecretKey'])",
        "Jwt__Issuer=$($source['Jwt__Issuer'])",
        "Jwt__Audience=$($source['Jwt__Audience'])",
        "Jwt__AccessTokenExpirationMinutes=$($source['Jwt__AccessTokenExpirationMinutes'])",
        "Jwt__RefreshTokenExpirationDays=$($source['Jwt__RefreshTokenExpirationDays'])",
        'ClickHouse__Enabled=true',
        "CLICKHOUSE_HOST=http://host.docker.internal",
        "CLICKHOUSE_PORT=$($credentials.clickhouse_port)",
        "CLICKHOUSE_DATABASE=$($credentials.clickhouse_database)",
        "CLICKHOUSE_USER=$($credentials.clickhouse_user)",
        "CLICKHOUSE_PASSWORD=$clickHousePassword"
    )
    [IO.File]::WriteAllLines($targetPath, $lines, [Text.UTF8Encoding]::new($false))
    git check-ignore -q -- $targetPath
    if ($LASTEXITCODE -ne 0) { throw 'runtime file is not ignored by Git' }
    $written = Get-Content -LiteralPath $targetPath
    foreach ($key in @('ConnectionStrings__ApplicationDatabase','ConnectionStrings__WarehouseDatabase','Jwt__SecretKey','CLICKHOUSE_HOST','CLICKHOUSE_PORT','CLICKHOUSE_DATABASE','CLICKHOUSE_USER','CLICKHOUSE_PASSWORD')) {
        if (-not (@($written | Where-Object { $_ -match "^$([regex]::Escape($key))=" }).Count -eq 1)) { throw "runtime key validation failed: $key" }
    }
    Write-Output 'API_ACCEPTANCE_RUNTIME_PREPARED=True'
}
catch {
    Write-Error 'API acceptance runtime preparation failed; sensitive values suppressed.'
    exit 1
}
