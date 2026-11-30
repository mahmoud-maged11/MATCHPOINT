[CmdletBinding()]
param(
    [string]$Python = "python",
    [switch]$Live
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$evidence = Join-Path $root "clickhouse\acceptance\loader-contract-$((Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')).json"
New-Item -ItemType Directory -Force (Split-Path $evidence) | Out-Null

& $Python -m unittest discover -s $PSScriptRoot -p "test_*.py" -v
if ($LASTEXITCODE -ne 0) { throw "Loader contract tests failed" }

$dryRun = & $Python (Join-Path $PSScriptRoot "gold_loader.py") --dry-run 2>&1
$dryExit = $LASTEXITCODE
$record = [ordered]@{
    acceptance_id = "CH-LOADER-CONTRACT"
    owner = "Andrew"
    git_sha = (git -C $root rev-parse HEAD).Trim()
    runtime = (& $Python --version 2>&1).Trim()
    expected = "Unit contract tests pass; dry-run requires configured PostgreSQL Gold and dependencies."
    unit_exit_code = 0
    dry_run_exit_code = $dryExit
    dry_run_output = ($dryRun -join "`n")
    status = if ($dryExit -eq 0) { "PASSED" } elseif ($Live) { "FAILED" } else { "PARTIAL" }
    executed_at_utc = (Get-Date).ToUniversalTime().ToString("o")
}
$record | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $evidence
Write-Host "Acceptance evidence: $evidence"
if ($Live -and $dryExit -ne 0) { exit $dryExit }
