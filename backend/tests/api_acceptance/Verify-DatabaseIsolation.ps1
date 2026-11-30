param(
    [string]$EnvironmentFile = (Join-Path $PSScriptRoot '../../../.runtime/backend-separation-acceptance.env')
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $EnvironmentFile)) { throw "Environment file not found: $EnvironmentFile" }
git check-ignore -q -- $EnvironmentFile
if ($LASTEXITCODE -ne 0) { throw 'Acceptance environment file must be ignored by Git.' }

$script = @'
set -eu
parse_conn() {
  conn="$1"
  host=$(printf '%s' "$conn" | sed -n 's/.*Host=\([^;]*\).*/\1/p')
  db=$(printf '%s' "$conn" | sed -n 's/.*Database=\([^;]*\).*/\1/p')
  user=$(printf '%s' "$conn" | sed -n 's/.*Username=\([^;]*\).*/\1/p')
  pass=$(printf '%s' "$conn" | sed -n 's/.*Password=\([^;]*\).*/\1/p')
}
parse_conn "$(printenv ConnectionStrings__ApplicationDatabase)"
test "$db" = matchpoint_app_acceptance
app_db="$db"; app_user="$user"; app_pass="$pass"; app_host="$host"
parse_conn "$(printenv ConnectionStrings__WarehouseDatabase)"
test "$db" = matchpoint_backend_acceptance
wh_db="$db"; wh_user="$user"; wh_pass="$pass"; wh_host="$host"
app_result=$(PGPASSWORD="$app_pass" psql -h "$app_host" -U "$app_user" -d "$app_db" -Atc "SELECT current_database(); SELECT has_schema_privilege(current_user,'app','USAGE'); SELECT has_table_privilege(current_user,'app.\"Users\"','SELECT,INSERT,UPDATE,DELETE');")
test "$(printf '%s\n' "$app_result" | tr '\n' ' ')" = 'matchpoint_app_acceptance t t '
wh_result=$(PGPASSWORD="$wh_pass" psql -h "$wh_host" -U "$wh_user" -d "$wh_db" -Atc "SELECT current_database(); SELECT has_table_privilege(current_user,'gold.fct_opportunities','SELECT'); SELECT has_table_privilege(current_user,'gold.fct_opportunities','UPDATE');")
test "$(printf '%s\n' "$wh_result" | tr '\n' ' ')" = 'matchpoint_backend_acceptance t f '
set +e
PGPASSWORD="$app_pass" psql -h "$app_host" -U "$app_user" -d "$wh_db" -Atc 'SELECT count(*) FROM gold.fct_opportunities;' >/dev/null 2>/dev/null
app_to_warehouse=$?
PGPASSWORD="$wh_pass" psql -h "$wh_host" -U "$wh_user" -d "$app_db" -Atc 'SELECT count(*) FROM app."Users";' >/dev/null 2>/dev/null
warehouse_to_app=$?
PGPASSWORD="$app_pass" psql -h "$app_host" -U "$app_user" -d matchpoint -Atc 'SELECT count(*) FROM gold.fct_opportunities;' >/dev/null 2>/dev/null
app_to_original=$?
PGPASSWORD="$wh_pass" psql -h "$wh_host" -U "$wh_user" -d matchpoint -Atc 'SELECT count(*) FROM gold.fct_opportunities;' >/dev/null 2>/dev/null
warehouse_to_original=$?
set -e
test "$app_to_warehouse" -ne 0
test "$warehouse_to_app" -ne 0
test "$app_to_original" -ne 0
test "$warehouse_to_original" -ne 0
printf '%s\n' 'DATABASE_ISOLATION=PASS' 'APP_RUNTIME_PRIVILEGES=PASS' 'WAREHOUSE_READONLY_PRIVILEGES=PASS' 'CROSS_DATABASE_ACCESS=DENIED' 'ORIGINAL_WAREHOUSE_ACCESS=DENIED'
'@
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($script))
$output = docker run --rm --add-host=host.docker.internal:host-gateway --env-file $EnvironmentFile postgres:16-alpine sh -c "echo $encoded | base64 -d | sh"
if ($LASTEXITCODE -ne 0) { throw 'Database isolation regression failed.' }
$output
