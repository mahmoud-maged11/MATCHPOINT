param(
    [string]$BaseUrl = 'http://127.0.0.1:18000',
    [string]$EnvironmentFile = (Join-Path $PSScriptRoot '../../../.runtime/backend-acceptance.env')
)

$ErrorActionPreference = 'Stop'

function Read-EnvironmentFile([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { throw "Environment file not found: $Path" }
    $values = @{}
    foreach ($line in Get-Content -LiteralPath $Path) {
        if ($line -match '^\s*([^#=]+?)\s*=\s*(.*)\s*$') { $values[$matches[1].Trim()] = $matches[2].Trim().Trim('"') }
    }
    return $values
}

$environment = Read-EnvironmentFile $EnvironmentFile
$results = [System.Collections.Generic.List[object]]::new()
function Add-Result([string]$Name, [bool]$Passed, [int]$Status, [string]$Evidence) {
    $results.Add([pscustomobject]@{ name = $Name; passed = $Passed; status = $Status; evidence = $Evidence })
    if (-not $Passed) { throw "Acceptance test failed: $Name ($Status) $Evidence" }
}
function Invoke-Api([string]$Method, [string]$Path, [object]$Body = $null, [string]$Token = $null) {
    $headers = @{ Accept = 'application/json' }
    if ($Token) { $headers.Authorization = "Bearer $Token" }
    $request = @{ Method = $Method; Uri = "$BaseUrl$Path"; Headers = $headers; UseBasicParsing = $true }
    if ($null -ne $Body) { $request.ContentType = 'application/json'; $request.Body = $Body | ConvertTo-Json -Depth 12 }
    try {
        $response = Invoke-WebRequest @request
        return [pscustomobject]@{ Status = [int]$response.StatusCode; Body = $response.Content }
    } catch {
        if ($_.Exception.Response) {
            $response = $_.Exception.Response
            $reader = [IO.StreamReader]::new($response.GetResponseStream())
            try { $body = $reader.ReadToEnd() } finally { $reader.Dispose() }
            return [pscustomobject]@{ Status = [int]$response.StatusCode; Body = $body }
        }
        throw
    }
}
function Assert-Api([string]$Name, [string]$Method, [string]$Path, [int[]]$ExpectedStatus, [object]$Body = $null, [string]$Token = $null) {
    $response = Invoke-Api $Method $Path $Body $Token
    $passed = $ExpectedStatus -contains $response.Status
    Add-Result $Name $passed $response.Status ("expected=" + ($ExpectedStatus -join '|'))
    $json = $null
    if ($response.Body) { try { $json = $response.Body | ConvertFrom-Json } catch {} }
    return [pscustomobject]@{ Response = $response; Json = $json }
}

Assert-Api 'GET /health' GET '/health' @(200) | Out-Null
Assert-Api 'GET /health/data-freshness' GET '/health/data-freshness' @(200) | Out-Null
$suffix = ([Guid]::NewGuid().ToString('N')).Substring(0, 16)
$email = "acceptance.$suffix@example.invalid"
$password = 'M!atchpoint9-ApiTest'
Assert-Api 'POST /auth/register' POST '/api/v1/auth/register' @(201) @{ email = $email; password = $password; full_name = 'Acceptance Tester' } | Out-Null
$login = Assert-Api 'POST /auth/login' POST '/api/v1/auth/login' @(200) @{ email = $email; password = $password }
$accessToken = $login.Json.data.access_token
$refreshToken = $login.Json.data.refresh_token
if ([string]::IsNullOrWhiteSpace($accessToken) -or [string]::IsNullOrWhiteSpace($refreshToken)) { throw 'Authentication response did not contain tokens.' }
Add-Result 'Authentication tokens present' $true 200 'token fields present; values suppressed'

# Two simultaneous refresh requests must serialize on the token row: exactly one
# can rotate the token, while the loser is treated as replay/reuse.
$raceEmail = "acceptance.race.$suffix@example.invalid"
$raceRegister = Assert-Api 'POST /auth/register concurrent-refresh user' POST '/api/v1/auth/register' @(201) @{ email = $raceEmail; password = $password; full_name = 'Concurrent Refresh Tester' }
$raceRefreshToken = $raceRegister.Json.data.refresh_token
Add-Type -AssemblyName System.Net.Http
$httpClient = [System.Net.Http.HttpClient]::new()
try {
    $refreshJson = @{ refresh_token = $raceRefreshToken } | ConvertTo-Json
    $refreshBody1 = [System.Net.Http.StringContent]::new($refreshJson, [Text.Encoding]::UTF8, 'application/json')
    $refreshBody2 = [System.Net.Http.StringContent]::new($refreshJson, [Text.Encoding]::UTF8, 'application/json')
    $task1 = $httpClient.PostAsync("$BaseUrl/api/v1/auth/refresh", $refreshBody1)
    $task2 = $httpClient.PostAsync("$BaseUrl/api/v1/auth/refresh", $refreshBody2)
    [System.Threading.Tasks.Task]::WhenAll($task1, $task2).GetAwaiter().GetResult() | Out-Null
    $raceStatuses = @([int]$task1.Result.StatusCode, [int]$task2.Result.StatusCode)
    $racePassed = ($raceStatuses -contains 401 -and $raceStatuses -contains 200 -and $raceStatuses.Count -eq 2)
    Add-Result 'Concurrent refresh rotation is atomic' $racePassed 200 'expected exactly one 200 and one 401; token values suppressed'
} finally {
    $httpClient.Dispose()
}

Assert-Api 'Unauthenticated protected endpoint denied' GET '/api/v1/users/me' @(401) | Out-Null
Assert-Api 'GET /users/me' GET '/api/v1/users/me' @(200) $null $accessToken | Out-Null
Assert-Api 'GET /users/me/profile' GET '/api/v1/users/me/profile' @(200) $null $accessToken | Out-Null
Assert-Api 'PATCH /users/me/profile' PATCH '/api/v1/users/me/profile' @(200) @{ full_name = 'Acceptance Tester Updated'; experience_level = 'mid_level'; preferred_location = 'Cairo'; preferred_work_modes = @('remote'); preferred_employment_types = @('full_time'); preferred_opportunity_types = @('job') } $accessToken | Out-Null
Assert-Api 'GET /users/me/skills' GET '/api/v1/users/me/skills' @(200) $null $accessToken | Out-Null
Assert-Api 'POST /users/me/skills' POST '/api/v1/users/me/skills' @(200, 201) @{ skill_key_or_name = 'Python'; proficiency_level = 'advanced' } $accessToken | Out-Null
Assert-Api 'DELETE /users/me/skills' DELETE '/api/v1/users/me/skills/python' @(200, 204, 404) $null $accessToken | Out-Null

Assert-Api 'GET /skills' GET '/api/v1/skills?q=python&limit=5' @(200) | Out-Null
Assert-Api 'GET /categories' GET '/api/v1/categories?q=data&limit=5' @(200) | Out-Null
$opportunities = Assert-Api 'GET /opportunities' GET '/api/v1/opportunities?page=1&page_size=5&sort=newest' @(200)
$items = @($opportunities.Json.data.items)
if ($items.Count -lt 1) { throw 'Opportunity endpoint returned no warehouse-backed items.' }
$opportunityId = [string]$items[0].opportunity_id
Add-Result 'Opportunity id returned' (-not [string]::IsNullOrWhiteSpace($opportunityId)) 200 'first item contains opportunity_id'
Assert-Api 'GET /opportunities/filters' GET '/api/v1/opportunities/filters' @(200) | Out-Null
Assert-Api 'GET /opportunities/{id}' GET "/api/v1/opportunities/$opportunityId" @(200) | Out-Null
Assert-Api 'GET /opportunities/{id}/sources' GET "/api/v1/opportunities/$opportunityId/sources" @(200) | Out-Null
Assert-Api 'GET /opportunities/{id}/match' GET "/api/v1/opportunities/$opportunityId/match" @(200) $null $accessToken | Out-Null
Assert-Api 'GET /opportunities/{id}/skill-gap' GET "/api/v1/opportunities/$opportunityId/skill-gap" @(200) $null $accessToken | Out-Null
Assert-Api 'GET /recommendations' GET '/api/v1/recommendations?page=1&page_size=5' @(200) $null $accessToken | Out-Null
Assert-Api 'GET /saved' GET '/api/v1/users/me/saved?page=1&page_size=5' @(200) $null $accessToken | Out-Null
Assert-Api 'GET /saved/{id} before save' GET "/api/v1/users/me/saved/$opportunityId" @(200, 404) $null $accessToken | Out-Null
Assert-Api 'PUT /saved/{id}' PUT "/api/v1/users/me/saved/$opportunityId" @(200, 201) @{ notes = 'Acceptance test'; application_status = 'saved' } $accessToken | Out-Null
Assert-Api 'GET /saved/{id} after save' GET "/api/v1/users/me/saved/$opportunityId" @(200) $null $accessToken | Out-Null
Assert-Api 'DELETE /saved/{id}' DELETE "/api/v1/users/me/saved/$opportunityId" @(200, 204) $null $accessToken | Out-Null
foreach ($path in @('/api/v1/insights/overview','/api/v1/insights/skills?limit=5','/api/v1/insights/organizations?limit=5','/api/v1/insights/categories?limit=5','/api/v1/insights/locations?limit=5','/api/v1/insights/trends?days=30','/api/v1/insights/work-modes','/api/v1/insights/sources','/api/v1/data-pulse','/api/v1/data-pulse/sources','/api/v1/data-pulse/freshness?recent_runs=5')) { Assert-Api "GET $path" GET $path @(200) | Out-Null }
Assert-Api 'POST /auth/refresh' POST '/api/v1/auth/refresh' @(200) @{ refresh_token = $refreshToken } | Out-Null
Assert-Api 'POST /auth/logout' POST '/api/v1/auth/logout' @(200) @{ refresh_token = $refreshToken } $accessToken | Out-Null
Assert-Api 'Refresh token revoked after logout' POST '/api/v1/auth/refresh' @(401) @{ refresh_token = $refreshToken } | Out-Null

$warehousePassword = $environment['BACKEND_ACCEPTANCE_WAREHOUSE_PASSWORD']
$warehouseUser = $environment['BACKEND_ACCEPTANCE_WAREHOUSE_USER']
$db = $environment['BACKEND_ACCEPTANCE_DATABASE']
if ([string]::IsNullOrWhiteSpace($warehousePassword) -or [string]::IsNullOrWhiteSpace($warehouseUser) -or [string]::IsNullOrWhiteSpace($db)) { throw 'Warehouse acceptance connection settings are incomplete.' }
$countOutput = docker exec -e "PGPASSWORD=$warehousePassword" matchpoint_postgres psql -U $warehouseUser -d $db -tAc "SELECT count(*) FROM gold.fct_opportunities;"
if ($LASTEXITCODE -ne 0) { throw "Warehouse count query failed with exit code $LASTEXITCODE." }
$warehouseCount = [int]($countOutput.Trim())
if ($warehouseCount -le 0) { throw 'Warehouse acceptance database returned no gold opportunities.' }
Add-Result 'Gold opportunity rows exist in isolated acceptance DB' $true 0 ("count=$warehouseCount")
$failed = @($results | Where-Object { -not $_.passed })
$report = [pscustomobject]@{ generated_utc = [DateTime]::UtcNow.ToString('o'); base_url = $BaseUrl; test_count = $results.Count; passed = $results.Count - $failed.Count; failed = $failed.Count; results = $results }
$reportPath = Join-Path $PSScriptRoot '../../../.runtime/api-acceptance-report.json'
$report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $reportPath -Encoding utf8
if ($failed.Count -gt 0) { throw "Acceptance completed with $($failed.Count) failed tests." }
Write-Output 'API_ACCEPTANCE=PASS'
Write-Output "TEST_COUNT=$($results.Count)"
Write-Output "PASSED=$($results.Count)"
Write-Output "REPORT=$reportPath"
