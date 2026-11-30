[CmdletBinding()]
param(
    [string]$PostgresContainer = 'matchpoint_postgres',
    [string]$ClickHouseContainer = 'matchpoint_clickhouse',
    [string]$PostgresDatabase = 'matchpoint_clickhouse_acceptance_gold_20261130',
    [string]$PostgresRole = 'matchpoint_clickhouse_acceptance_gold_ro',
    [string]$ClickHouseDatabase = 'matchpoint_analytics_acceptance_gold_20261130',
    [string]$ClickHouseUser = 'matchpoint_clickhouse_acceptance_gold'
)

$ErrorActionPreference = 'Stop'
$runtime = Join-Path (Split-Path -Parent $PSScriptRoot) '.runtime'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$credentialFile = Join-Path $runtime 'clickhouse-acceptance.credentials.json'

function Invoke-DockerChecked([string[]]$Arguments) {
    $output = & docker @Arguments
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) { throw "Docker command failed ($exitCode): docker $($Arguments -join ' ')`n$($output -join "`n")" }
    return $output
}

function Invoke-AdminSql([string]$Container, [string]$Database, [string]$Sql) {
    $output = $Sql | & docker exec -i $Container psql -U matchpoint -d $Database -v ON_ERROR_STOP=1 -X -q -A -t
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) { throw "Database command failed ($exitCode) in $Database`n$($output -join "`n")" }
    return $output
}

function Invoke-ReadOnlySql([string]$Database, [string]$Role, [string]$Password, [string]$Sql, [bool]$ExpectSuccess) {
    # The password is supplied through an ephemeral container-side pgpass file,
    # never as a psql or docker command-line argument.
    $pgpass = "*:*:*:$Role`:$Password`n"
    $writePass = $pgpass | & docker exec -i $PostgresContainer sh -c 'umask 077; cat > /tmp/matchpoint-acceptance.pgpass'
    $writePassExit = $LASTEXITCODE
    if ($writePassExit -ne 0) { throw "Could not create ephemeral pgpass ($writePassExit)" }
    try {
        $output = $Sql | & docker exec -i $PostgresContainer sh -c "PGPASSFILE=/tmp/matchpoint-acceptance.pgpass psql -U $Role -d $Database -v ON_ERROR_STOP=1 -X -q"
        $exitCode = $LASTEXITCODE
        if ($ExpectSuccess -and $exitCode -ne 0) { throw "Expected read-only SQL to succeed: $($output -join "`n")" }
        if (-not $ExpectSuccess -and $exitCode -eq 0) { throw "Expected permission denial but SQL succeeded: $Sql" }
        return [pscustomobject]@{ ExitCode = $exitCode; Output = ($output -join "`n") }
    } finally {
        $cleanup = & docker exec $PostgresContainer rm -f /tmp/matchpoint-acceptance.pgpass
        $cleanupExit = $LASTEXITCODE
        if ($cleanupExit -ne 0) { throw "Could not remove ephemeral pgpass ($cleanupExit)" }
    }
}

function New-Secret {
    $bytes = [byte[]]::new(32)
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return [Convert]::ToBase64String($bytes)
}

function Set-ProtectedFileAcl([string]$Path) {
    $principal = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $file = [System.IO.FileInfo]::new($Path)
    $acl = $file.GetAccessControl()
    $acl.SetAccessRuleProtection($true, $false)
    $rights = [System.Security.AccessControl.FileSystemRights]::Read -bor [System.Security.AccessControl.FileSystemRights]::Write
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $principal,
        $rights,
        [System.Security.AccessControl.InheritanceFlags]::None,
        [System.Security.AccessControl.PropagationFlags]::None,
        [System.Security.AccessControl.AccessControlType]::Allow)
    $acl.SetAccessRule($rule)
    $file.SetAccessControl($acl)
}

$pgPassword = New-Secret
$chPassword = New-Secret

$required = Invoke-AdminSql $PostgresContainer $PostgresDatabase "SELECT count(*) FROM information_schema.tables WHERE table_schema='gold' AND table_name='fct_opportunities';"
if (($required -join '').Trim() -ne '1') { throw "Acceptance database does not contain the required Gold tables; use the approved Gold-bearing backup." }

# Password-bearing SQL is delivered on stdin; the values are not arguments.
$roleExists = Invoke-AdminSql $PostgresContainer 'postgres' "SELECT 1 FROM pg_roles WHERE rolname='$PostgresRole';"
if (($roleExists -join '').Trim() -eq '1') {
    Invoke-AdminSql $PostgresContainer 'postgres' "ALTER ROLE $PostgresRole PASSWORD '$(($pgPassword -replace '''', ''''''))' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;"
} else {
    Invoke-AdminSql $PostgresContainer 'postgres' "CREATE ROLE $PostgresRole LOGIN PASSWORD '$(($pgPassword -replace '''', ''''''))' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;"
}
Invoke-AdminSql $PostgresContainer 'postgres' "GRANT CONNECT ON DATABASE $PostgresDatabase TO $PostgresRole;"
Invoke-AdminSql $PostgresContainer $PostgresDatabase "REVOKE ALL ON DATABASE $PostgresDatabase FROM $PostgresRole; GRANT CONNECT ON DATABASE $PostgresDatabase TO $PostgresRole; REVOKE ALL ON SCHEMA public, gold FROM $PostgresRole; GRANT USAGE ON SCHEMA gold TO $PostgresRole; REVOKE ALL ON ALL TABLES IN SCHEMA gold FROM $PostgresRole; GRANT SELECT ON ALL TABLES IN SCHEMA gold TO $PostgresRole; ALTER DEFAULT PRIVILEGES IN SCHEMA gold GRANT SELECT ON TABLES TO $PostgresRole;"

$chSetup = @"
CREATE DATABASE IF NOT EXISTS $ClickHouseDatabase;
CREATE USER IF NOT EXISTS $ClickHouseUser IDENTIFIED WITH sha256_password BY '$chPassword';
ALTER USER $ClickHouseUser IDENTIFIED WITH sha256_password BY '$chPassword';
REVOKE ALL ON *.* FROM $ClickHouseUser;
GRANT SELECT, INSERT, CREATE TABLE, DROP TABLE, ALTER TABLE, CREATE VIEW, DROP VIEW ON $ClickHouseDatabase.* TO $ClickHouseUser;
"@
$chXml = "<clickhouse><profiles><acceptance><readonly>0</readonly></acceptance></profiles><users><$ClickHouseUser><password_sha256_hex></password_sha256_hex><profile>acceptance</profile><networks><ip>::/0</ip></networks></$ClickHouseUser></users></clickhouse>"
# The SQL is piped to the administrative client. The acceptance user's secret
# is retained only in the protected runtime file and process environment.
$chOutput = $chSetup | & docker exec -i $ClickHouseContainer clickhouse-client --multiquery
$chExit = $LASTEXITCODE
if ($chExit -ne 0) { throw "ClickHouse provisioning failed ($chExit): $($chOutput -join "`n")" }

# Verify PostgreSQL with real privilege failures. PGOPTIONS alone is not used
# as proof; the role has no UPDATE/CREATE privileges and both writes must fail.
Invoke-ReadOnlySql $PostgresDatabase $PostgresRole $pgPassword 'SELECT current_user, current_database(), current_setting(''transaction_read_only'');' $true | Out-Null
Invoke-ReadOnlySql $PostgresDatabase $PostgresRole $pgPassword 'UPDATE gold.fct_opportunities SET title=title;' $false | Out-Null
Invoke-ReadOnlySql $PostgresDatabase $PostgresRole $pgPassword 'CREATE TABLE gold.__acceptance_write_probe (x integer);' $false | Out-Null

$credential = [ordered]@{
    postgres_host = 'localhost'; postgres_port = 5432; postgres_database = $PostgresDatabase
    postgres_user = $PostgresRole; postgres_password = (ConvertTo-SecureString $pgPassword -AsPlainText -Force | ConvertFrom-SecureString)
    postgres_schema = 'gold'; clickhouse_host = 'localhost'; clickhouse_port = 8123
    clickhouse_database = $ClickHouseDatabase; clickhouse_user = $ClickHouseUser
    clickhouse_password = (ConvertTo-SecureString $chPassword -AsPlainText -Force | ConvertFrom-SecureString)
}
$credential | ConvertTo-Json | Set-Content -LiteralPath $credentialFile -Encoding UTF8
Set-ProtectedFileAcl $credentialFile
Write-Output "ACCEPTANCE_CREDENTIALS=$credentialFile"
Write-Output 'POSTGRES_READ_ONLY_PERMISSION_DENIALS=PASS'
