$ErrorActionPreference = 'Stop'
$baseUrl = 'http://127.0.0.1:5081'

function Invoke-Analytical([string]$Path) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri ($baseUrl + $Path) -TimeoutSec 30
        if ([int]$response.StatusCode -ne 200) { throw 'unexpected status' }
        return ($response.Content | ConvertFrom-Json)
    }
    catch {
        throw "analytical endpoint failed: $Path"
    }
}

function Assert-Fields($Object, [string[]]$Expected, [string]$Name) {
    $actual = @($Object.PSObject.Properties.Name | Sort-Object)
    $expectedSorted = @($Expected | Sort-Object)
    if ((ConvertTo-Json $actual -Compress) -ne (ConvertTo-Json $expectedSorted -Compress)) { throw "contract mismatch: $Name" }
}

$overview = Invoke-Analytical '/api/v1/insights/overview'
if (-not $overview.success) { throw 'Insights overview did not return success' }
Assert-Fields $overview @('success','data','error','meta') 'Insights envelope'
Assert-Fields $overview.data @('total_canonical_opportunities','active_canonical_opportunities','expired_canonical_opportunities','closed_canonical_opportunities','unknown_status_canonical_opportunities','total_source_listings','multi_source_opportunities','disclosed_salary_opportunities','dataset_scope_note','by_opportunity_type','by_experience_level') 'Insights overview DTO'
if ([int64]$overview.data.total_canonical_opportunities -ne 22164 -or [int64]$overview.data.total_source_listings -ne 22202) { throw 'Insights KPI parity failed' }
'GET /api/v1/insights/overview: 200; contract=unchanged; KPI=22164/22202'

$routes = @(
    @{ Path='/api/v1/insights/skills?limit=5'; Name='GET /api/v1/insights/skills'; Fields=@('skill_key','skill_name','skill_group','is_candidate_skill','canonical_opportunity_count','active_opportunity_count','share_of_opportunities_with_skills') },
    @{ Path='/api/v1/insights/organizations?limit=5'; Name='GET /api/v1/insights/organizations'; Fields=@('organization_key','organization_name','canonical_opportunity_count','active_opportunity_count') },
    @{ Path='/api/v1/insights/categories?limit=5'; Name='GET /api/v1/insights/categories'; Fields=@('category_key','category_name','canonical_opportunity_count','active_opportunity_count','expired_opportunity_count','closed_opportunity_count','unknown_opportunity_count','disclosed_salary_opportunity_count') },
    @{ Path='/api/v1/insights/locations?limit=5'; Name='GET /api/v1/insights/locations'; Fields=@('location_key','location_display','standardized_city','standardized_governorate','standardized_country','country_code','is_online_location_label','is_unreported_location','canonical_opportunity_count','active_opportunity_count') },
    @{ Path='/api/v1/insights/trends?days=30'; Name='GET /api/v1/insights/trends'; Fields=@('published_date','published_year','published_month','opportunity_type','effective_status','canonical_opportunity_count','multi_source_opportunity_count','disclosed_salary_opportunity_count') },
    @{ Path='/api/v1/insights/work-modes'; Name='GET /api/v1/insights/work-modes'; Fields=@('work_modes','employment_types') },
    @{ Path='/api/v1/insights/sources'; Name='GET /api/v1/insights/sources'; Fields=@('source_name','source_display_name','source_authority_rank','total_source_listings','canonical_opportunities_contributed','primary_canonical_opportunities','multi_source_listings','primary_active_opportunities') }
)
foreach ($route in $routes) {
    $payload = Invoke-Analytical $route.Path
    if (-not $payload.success) { throw "$($route.Name) did not return success" }
    Assert-Fields $payload @('success','data','error','meta') "$($route.Name) envelope"
    if ($route.Name -eq 'GET /api/v1/insights/work-modes') { Assert-Fields $payload.data $route.Fields $route.Name }
    else { if (@($payload.data).Count -gt 0) { Assert-Fields @($payload.data)[0] $route.Fields $route.Name } }
    '{0}: 200; contract=unchanged; rows={1}' -f $route.Name,@($payload.data).Count
}

$pulse = Invoke-Analytical '/api/v1/data-pulse'
if (-not $pulse.success) { throw 'DataPulse overview did not return success' }
Assert-Fields $pulse @('success','data','error','meta') 'DataPulse envelope'
Assert-Fields $pulse.data @('supported_sources_count','total_source_listings','total_canonical_opportunities','multi_source_opportunities','last_successful_collection_at','last_validated_warehouse_refresh_at','latest_observed_listing_at','total_collection_runs','completed_collection_runs','failed_collection_runs','orchestration_status') 'DataPulse overview DTO'
if ([int64]$pulse.data.total_canonical_opportunities -ne 22164 -or [int64]$pulse.data.total_source_listings -ne 22202 -or [int]$pulse.data.supported_sources_count -ne 8) { throw 'DataPulse KPI parity failed' }
'GET /api/v1/data-pulse: 200; contract=unchanged; KPI=8/22164/22202'

$pulseRoutes = @(
    @{ Path='/api/v1/data-pulse/sources'; Name='GET /api/v1/data-pulse/sources'; Fields=@('source_name','source_display_name','collection_approach','total_source_listings','canonical_opportunities_contributed','primary_canonical_opportunities','total_runs','completed_runs','failed_runs','total_records_received','total_records_invalid_reported','total_invalid_records_persisted','latest_run_started_at','latest_run_status','latest_seen_at') },
    @{ Path='/api/v1/data-pulse/freshness?recent_runs=5'; Name='GET /api/v1/data-pulse/freshness'; Fields=@('warehouse_lifecycle_evaluated_at','latest_collected_at','latest_seen_at','recent_runs') }
)
foreach ($route in $pulseRoutes) {
    $payload = Invoke-Analytical $route.Path
    if (-not $payload.success) { throw "$($route.Name) did not return success" }
    Assert-Fields $payload @('success','data','error','meta') "$($route.Name) envelope"
    if ($route.Name -eq 'GET /api/v1/data-pulse/freshness') { Assert-Fields $payload.data $route.Fields $route.Name }
    else { if (@($payload.data).Count -gt 0) { Assert-Fields @($payload.data)[0] $route.Fields $route.Name } }
    '{0}: 200; contract=unchanged; rows={1}' -f $route.Name,@($payload.data).Count
}

'CLICKHOUSE_HTTP_ANALYTICAL_ACCEPTANCE=PASS'
