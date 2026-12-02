<#
Operational helper for the acceptance Airflow stack.

Usage (from the repo root):
  powershell -NoProfile -ExecutionPolicy Bypass -File .\airflow\scripts\af.ps1 <command> [target]

Commands: config | build | init | up | down | ps | health | dags | errors | logs [service] | trigger <dag_id>
          | runs <dag_id> | restart <service> | password | stats

'down' never removes volumes. Wiping data (down -v) is intentionally not exposed here.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('config', 'build', 'init', 'up', 'down', 'ps', 'health', 'dags', 'errors', 'logs', 'trigger', 'runs', 'restart', 'password', 'stats')]
    [string]$Command,
    [Parameter(Position = 1)][string]$Target,
    [string]$EnvFile = "D:\MATCHPOINT_work\acceptance\airflow.env",
    [string]$Project = "mpacc_af"
)

$ErrorActionPreference = "Stop"
$ComposeFile = Join-Path (Split-Path $PSScriptRoot -Parent) "docker-compose.yml"

if (-not (Test-Path $EnvFile)) { throw "Env file not found: $EnvFile" }

# Identity guard: this helper only operates on the isolated acceptance environment.
$envMap = @{}
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') { $envMap[$Matches[1]] = $Matches[2] }
}
if ($envMap['ENV_ID'] -ne 'mpacc-acceptance') { throw "Refusing to run: ENV_ID is not 'mpacc-acceptance'." }
if ($envMap['WAREHOUSE_HOST'] -ne 'mpacc_warehouse') { throw "Refusing to run: WAREHOUSE_HOST must be 'mpacc_warehouse'." }
if ($envMap['WAREHOUSE_DB'] -ne 'matchpoint_dev') { throw "Refusing to run: WAREHOUSE_DB must be 'matchpoint_dev'." }
if ($Project -ne 'mpacc_af') { throw "Refusing to run: unexpected Compose project '$Project'." }

function Get-GitSha {
    # Commit the working tree is based on; "-dirty" marks uncommitted changes. Used only as handoff evidence.
    $repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
    try {
        $sha = (& git -C $repo rev-parse HEAD 2>$null)
        if ($LASTEXITCODE -ne 0 -or -not $sha) { return "unknown" }
        $dirty = (& git -C $repo status --porcelain 2>$null)
        if ($dirty) { return "$sha-dirty" }
        return "$sha"
    } catch { return "unknown" }
}

function DC {
    # Simple function on purpose: flags such as -T or -d must reach docker untouched.
    $ErrorActionPreference = "Continue"
    if (-not $env:GIT_SHA) { $env:GIT_SHA = Get-GitSha }
    & docker compose -p $Project -f $ComposeFile --env-file $EnvFile @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose $($args -join ' ') failed (exit $LASTEXITCODE)" }
}

switch ($Command) {
    'config'  { DC config --quiet; Write-Host "Compose configuration is valid." }
    'build'   { DC build airflow-init }
    'init'    { DC run --rm airflow-init }
    'up'      { DC up -d }
    'down'    { DC down }
    'ps'      { DC ps -a }
    'health'  {
        DC ps
        Write-Host "`n-- api-server health --"
        DC exec -T airflow-api-server curl -s http://localhost:8080/api/v2/monitor/health
        Write-Host "`n`n-- scheduler health (HTTP status) --"
        DC exec -T airflow-scheduler curl -s -o /dev/null -w "%{http_code}" http://localhost:8974/health
        Write-Host ""
    }
    'dags'    { DC exec -T airflow-scheduler airflow dags list }
    'errors'  { DC exec -T airflow-scheduler airflow dags list-import-errors }
    'logs'    {
        $svc = if ($Target) { $Target } else { 'airflow-scheduler' }
        DC logs --tail 100 $svc
    }
    'trigger' {
        if (-not $Target) { throw "Usage: af.ps1 trigger <dag_id>" }
        DC exec -T airflow-scheduler airflow dags unpause $Target
        DC exec -T airflow-scheduler airflow dags trigger $Target
    }
    'runs'    {
        if (-not $Target) { throw "Usage: af.ps1 runs <dag_id>" }
        DC exec -T airflow-scheduler airflow dags list-runs $Target
    }
    'restart' {
        if (-not $Target) { throw "Usage: af.ps1 restart <service>" }
        DC restart $Target
    }
    'password' {
        DC exec -T airflow-api-server sh -c "cat /opt/airflow/simple_auth_manager_passwords.json.generated 2>/dev/null || find / -name '*simple_auth_manager_passwords*' 2>/dev/null"
    }
    'stats'   { & docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}" }
}